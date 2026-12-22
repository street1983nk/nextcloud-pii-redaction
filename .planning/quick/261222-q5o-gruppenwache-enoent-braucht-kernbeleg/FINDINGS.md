# Befunde: ENOENT braucht den Beleg des Kerns, watch_failed nennt seinen Fehler, Kontrolle (d) strenger (Quick 261222-q5o)

Stand 23.12.2026, Zweig `worktree-agent-a929adae4de552bb2` auf dem lokalen main `4f02767`.
Nichts gepusht. Docker lief hier nicht, WSL wurde nicht benutzt. Keine GitHub-API in diesem Quick;
die drei Protokolle aus Quick 261222-owa lagen noch vor.

## 1. Was hidepid und ein fehlendes /proc liefern, aus dem Kernquelltext (v7.0)

**Die Werte und Namen**, `include/linux/proc_fs.h` und `fs/proc/root.c`:

```c
	HIDEPID_OFF	  = 0,
	HIDEPID_NO_ACCESS = 1,
	HIDEPID_INVISIBLE = 2,
	HIDEPID_NOT_PTRACEABLE = 4, /* Limit pids to only ptraceable pids */
```

`proc_parse_hidepid_param` nimmt die Zahl oder den Namen: `"noaccess"` ist 1, `"invisible"` ist
2, `"ptraceable"` ist 4. Der Wert 3 ist ungültig (`valid_hidepid`).

**Wer sehen darf**, `fs/proc/base.c`, `has_pid_permissions` (Zeile 745):

```c
	if (fs_info->hide_pid == HIDEPID_NOT_PTRACEABLE)
		return ptrace_may_access(task, PTRACE_MODE_READ_FSCREDS);

	if (fs_info->hide_pid < hide_pid_min)
		return true;
	if (in_group_p(fs_info->pid_gid))
		return true;
	return ptrace_may_access(task, PTRACE_MODE_READ_FSCREDS);
```

**open eines Eintrags**, `proc_pid_permission` (Zeile 765):

```c
	has_perms = has_pid_permissions(fs_info, task, HIDEPID_NO_ACCESS);
	...
	if (!has_perms) {
		if (fs_info->hide_pid == HIDEPID_INVISIBLE) {
			/* ... If a process may not stat() a file, it shouldn't be seen in procfs at all. */
			return -ENOENT;
		}
		return -EPERM;
	}
```

Bei `ptraceable` scheitert schon die Namenssuche, `proc_pid_lookup` (Zeile 3504): `if
(fs_info->hide_pid == HIDEPID_NOT_PTRACEABLE) { if (!has_pid_permissions(fs_info, task,
HIDEPID_NO_ACCESS)) goto out_put_task; }`, und `result` steht dort noch auf `ERR_PTR(-ENOENT)`.

**Auflisten**, `proc_pid_readdir` (Zeile 3573): `if (!has_pid_permissions(fs_info, iter.task,
HIDEPID_INVISIBLE)) continue;`. Der Eintrag fehlt in der Liste, ohne Fehler.

**Eigene Prozesse**, `kernel/ptrace.c`, `__ptrace_may_access` (Zeile 276): derselbe Prozess
kommt immer durch (`if (same_thread_group(task, current)) return 0;`), dieselbe uid und gid kommt
durch die Rechteprüfung (`goto ok;`), und danach:

```c
	mm = task->mm;
	if (mm &&
	    ((get_dumpable(mm) != SUID_DUMP_USER) &&
	     !ptrace_has_cap(mm->user_ns, mode)))
	    return -EPERM;
	return security_ptrace_access_check(task, mode);
```

### Die Tabelle

| Lage | fremder Prozess: open | fremder Prozess: Liste | eigene uid, dumpable | eigene uid, nicht dumpable |
|---|---|---|---|---|
| kein hidepid (0) | lesbar | sichtbar | lesbar | lesbar |
| noaccess (1) | EPERM | sichtbar | lesbar | EPERM |
| invisible (2) | ENOENT | fehlt | lesbar | ENOENT, fehlt in der Liste |
| ptraceable (4) | ENOENT | fehlt | lesbar, wenn kein LSM ablehnt | ENOENT, fehlt in der Liste |
| /proc nicht eingehängt | ENOENT | ENOENT (Ordner fehlt) oder leer | ENOENT | ENOENT |
| /proc eines anderen pid-Namensraums | ENOENT oder ein fremder Prozess | andere Nummern | ENOENT oder fremd | ebenso |

**Der Fall ist enger als gedacht, soweit es hidepid betrifft.** Die Wache liest Einträge von
Prozessen derselben uid 10001, und hidepid verbirgt einen solchen Prozess nur, solange er nicht
dumpable ist. Die Kinder des Produkts sind es: sie werden per execve eines lesbaren Programms
gestartet, und die Wache beginnt erst danach zu zählen. Nicht dumpable sind der Server selbst
(`main.py` setzt `PR_SET_DUMPABLE` auf 0) und `frpc` (0711, nicht lesbar); beide sind keine
Gruppenführer, die die Wache beobachtet. Im Abbild ist `/proc` ohne hidepid eingehängt.

**Der Fall ohne jede Bedingung ist das fehlende oder falsche `/proc`.** Dort antwortet jeder
Eintrag mit ENOENT, auch der eines lebenden Kindes.

## 2. Welche Prüfung eindeutig ist

Zwei Wege standen zur Wahl.

| | eigener Eintrag `/proc/self/stat` lesbar | Signal 0 an die pid des Führers |
|---|---|---|
| fängt fehlendes `/proc` | ja | ja |
| fängt `/proc` eines anderen Namensraums | nur über die Nummer | ja, der Kern rechnet im eigenen Namensraum |
| fängt einen verborgenen Führer (hidepid, nicht dumpable) | **nein**: der eigene Eintrag ist immer sichtbar (`same_thread_group`) | ja |
| braucht `/proc` | ja | nein |
| Kosten | open und read, nur im ENOENT-Weg | ein Systemaufruf, nur im ENOENT-Weg |

Gewählt ist **Signal 0**. Der eigene Eintrag beweist nur, dass `/proc` da ist, nicht, dass es den
Führer zeigen würde. Signal 0 fragt den Kern nach dem Prozess selbst, auf einem Weg, der mit
`/proc` nichts zu tun hat.

`kernel/signal.c`, `kill_pid_info_type` (Zeile 1449):

```c
	int error = -ESRCH;
	...
		p = pid_task(pid, PIDTYPE_PID);
		if (p)
			error = group_send_sig_info(sig, info, p, type);
```

- ESRCH genau dann, wenn keine Aufgabe diese pid als ihre eigene trägt. Das gilt ab dem Abräumen
  des Führers, auch wenn Nachkommen seiner Gruppe leben und die pid als Gruppennummer weiterlebt.
- Ein Zombie ist noch eine solche Aufgabe: Antwort ohne Fehler.
- EPERM wäre ein Prozess, der da ist und nicht uns gehört.

Die drei Urteile der Zählung bei ENOENT am Eintrag des Führers:

| Antwort des Kerns | Urteil |
|---|---|
| ESRCH | weg, Zählung 0 |
| kein Fehler | Sichtverlust `hidden` (Eintrag fehlt, Prozess ist da) |
| jeder andere Fehler | Sichtverlust `probe` |

ESRCH am Eintrag selbst (read nach dem Abräumen) braucht keine zweite Auskunft: das sagt nur
procfs, und nur über eine Aufgabe, die es kannte. Kein fehlendes `/proc` und kein hidepid kann
es auslösen.

## 3. Kosten je Zählung

- **Normaler Weg (der Führer antwortet): unverändert.** Kein zusätzlicher Aufruf. Gehalten von
  `test_a_count_of_a_leader_that_answers_asks_the_kernel_nothing`: der Kern wird nicht gefragt,
  und es bleibt bei einem Lesen des Führers plus einem je Eintrag. Gemessen ist dieser Weg in
  `l_02_01_count_cost` (Lauf 51004526138: 0,322 ms bei einer Gruppe von 6, 2,567 ms bei 1001
  Prozessen); an ihm ändert sich nichts.
- **Weg des fehlenden Eintrags: vorher ein gescheitertes open, jetzt dazu ein `kill(pid, 0)`.**
  Dieser Weg wird je Kind höchstens ein paar Mal gegangen (zwischen dem Abräumen und dem Abbruch
  der Wache). In Mikrosekunden ist er hier nicht messbar; die neue Containermessung
  `l_02_01_exit_hidden` trägt ihn als `gone_ms` (Mittel über 20 Zählungen) und hält ihn unter dem
  vorhandenen Tor von 25 ms.

## 4. Rote Belege und Mutationen

Befehl überall: `uv run --frozen pytest tests/test_groupwatch.py tests/test_child.py -p
no:cacheprovider -q`, Ausgabe in eine Datei, Exit-Code angehängt.

**Punkt 1, rot auf dem unveränderten Produktcode** (Commit 3d48241, zweimal gleich):
`10 failed, 114 passed, 6 skipped`, Exit 1. Auszug:

```
E       AssertionError: assert 0 == SightLost(at='hidden', exc_type='FileNotFoundError', errno=2)
E       AssertionError: the 0 was given without asking the kernel
FAILED tests/test_groupwatch.py::test_a_watch_without_a_proc_ends_the_group_and_says_so_instead_of_counting_zero_for_ever
FAILED tests/test_child.py::test_a_child_whose_entry_is_missing_while_it_lives_is_ended_by_the_watcher
```

Grün nach dem Fix (a730b4c): `130 passed, 7 skipped`.

**Punkt 2, rot** (Commit vor 2986739): `3 failed, 129 passed, 7 skipped`,
`AttributeError: 'LogRecord' object has no attribute 'exc_type'`; die Zeile trug nur `child` und
`group_limit`. Grün danach.

**Mutationen**, jede einmal rot gesehen:

| Mutation | Ergebnis |
|---|---|
| Q1 der stille Fall wird wieder still (fehlender Eintrag bei lebendem Prozess ist 0) | 7 failed, 123 passed |
| Q2a der Wettlauf kommt zurück über ENOENT (ESRCH des Kerns gilt als `hidden`) | 5 failed, 125 passed |
| Q2b der Wettlauf kommt zurück über ESRCH am Eintrag (wieder Sichtverlust) | 7 failed, 123 passed |
| Q3 eine gescheiterte Frage an den Kern gilt als "weg" | 3 failed, 127 passed |
| Q4 die Frage geht an die Gruppe statt an die pid (`-pid`) | 1 failed, 129 passed |
| Q5 die Windows-Schranke fehlt | 1 failed (der Test, der sie hält) |
| Q6 `watch failed` verliert `exc_type` und `errno` | 3 failed, 129 passed |
| Q7 Fehlertext statt Klassenname | 3 failed, 129 passed |
| Q8 `errno` wird ungeprüft weitergegeben | 1 failed, 131 passed |
| Q9 Kontrolle (d): irgendein Urteil genügt (die alte Bedingung) | 5 failed, 61 passed (nur test_groupwatch.py) |
| Q10 Kontrolle (d): das Urteil wird am falschen Kind notiert | 2 failed, 64 passed (nur test_groupwatch.py) |

## 5. Kontrolle (d), wie sicher

Neue Erwartung: die Urteile des Sensitivitätslaufs sind genau `[(soffice, over_limit)]`.

- **Aus dem Code:** `WatchLog(limit=0, profile="soffice")` reicht die Schwelle 0 nur dem Kind
  `soffice`; jedes Kind davor zählt mit der Schwelle 64 bei einer gemessenen Spitze von 1 und
  bekommt kein Urteil. Am Kind `soffice` kommt die erste Zählung sofort, der Führer lebt, 1 ist
  größer als 0.
- **Aus den Protokollen:** die zwei grünen Läufe tragen `watch=over_limit` als einziges Wort
  (51004526138 amd64, 50503541045 arm64), der rote Lauf 50609170253 `watch=not_observable` bei
  `reason=damaged`.
- **Nicht beobachtet:** an welchem Kind das Urteil fiel. Das stand bisher in keiner Zeile; es ist
  aus dem Code geschlossen. Die Messzeile trägt es jetzt als `watch_on=<kind:urteil>`.

Sicherheit: hoch für das Wort und die Anzahl (zwei Beobachtungen, beide Architekturen, plus Code),
gut für das Kind (nur Code). Ein Fehlschlag im Container nennt Kind und Wort, zum Beispiel
`the watch answered not_observable at precheck, a child that keeps the threshold of the product`.

## 6. Die aufgeschobene Messung

Im nächsten Lauf von "Sandbox and network proof", auf beiden Architekturen:

1. `key=l_02_01_exit_hidden ...` muss tragen: `asked_live=there
   blind_live=lost/hidden/FileNotFoundError/2 asked_zombie=there
   blind_zombie=lost/hidden/FileNotFoundError/2 asked_gone=ProcessLookupError/3 blind_gone=0
   real_gone=0 orphans=<mindestens 1> asked_orphaned=ProcessLookupError/3 count_orphaned=0 left=0`
   und ein `gone_ms` weit unter 25.
2. `key=l_02_01_sensitivity ... watch=over_limit watch_on=soffice:over_limit`.
3. Die Messungen aus Quick 261222-owa unverändert (`l_02_01_exit_kernel`, `_race`, `_product`).
   In `l_02_01_exit_race` geht jetzt jede Zählung nach dem Abräumen über die Frage an den Kern;
   `lost=-` muss bleiben.
4. Schon in "Python gates" (python.yml, ohne Container): der Linux-markierte Test
   `test_the_real_kernel_knows_a_living_process_a_zombie_and_no_collected_one` fragt den echten
   Kern nach einem lebenden Prozess, einem Zombie und einem abgeräumten Kind.

Fehlschlag: einer dieser Tests rot oder das Schlüssel-Tor des Moduls, das jetzt auch
`l_02_01_exit_hidden` verlangt.

Was bis dahin unbelegt bleibt: dass `kill(pid, 0)` am Kern des Runners so antwortet, wie der
Quelltext sagt (lebend, Zombie, abgeräumt, Führer weg mit lebendem Nachkommen); die neue
Containermessung selbst (sie braucht `sh`, `sleep`, `cat` und `os.waitid`); und die verschärfte
Kontrolle (d) im Container.

## 7. Befunde unterwegs, benannt und nicht behoben

1. **Die Zählung überspringt Einträge, die sie nicht lesen darf.** In der Schleife über die Liste
   gilt jeder OSError als "Eintrag ist zwischen Auflisten und Lesen verschwunden". Unter
   `hidepid=noaccess` antwortet ein nicht dumpabler Prozess derselben uid aber mit EPERM, und
   unter `invisible` fehlt er in der Liste: ein solches Mitglied der Gruppe würde still nicht
   mitgezählt. Im Abbild ohne hidepid tritt das nicht auf. EPERM dort als Sichtverlust zu werten,
   würde die Wache unter `noaccess` an `frpc` (nicht dumpable) jedes Kind töten lassen; das ist
   ein eigener Entscheid.
2. **`_kill_group` unterdrückt nur ProcessLookupError.** Ein EPERM beim Kill (die pid gehört
   inzwischen einem fremden Prozess) verließe die Wache als Ausnahme, vor `reap_group`. Dafür
   müsste eine pid binnen Mikrosekunden neu vergeben werden; nicht neu, nicht angefasst.
3. **Neuvergabe der pid:** antwortet der Kern "vorhanden", weil die pid des abgeräumten Führers
   schon wieder vergeben ist, wäre das ein falscher Sichtverlust. Die pid-Vergabe läuft zyklisch;
   vor dem Fix hätte dieselbe Lage den Eintrag eines fremden Prozesses lesen lassen.
4. **Mein eigener Fehlgriff:** ein `git checkout HEAD -- .planning` am Ende eines Befehls hat die
   gerade gemachte Änderung an 01-SKELETON.md verworfen. Nichts anderes war dort uncommittet; die
   Änderung ist neu angewendet, abgeglichen (31 Schlüssel) und committet.
