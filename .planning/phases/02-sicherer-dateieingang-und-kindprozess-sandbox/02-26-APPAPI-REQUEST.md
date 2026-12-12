# Anfrage an AppAPI/HaRP: eigene uid je ExApp oder ein pids-Limit der cgroup

**Entwurf. Versendet oder als Issue eröffnet wird diese Anfrage nur vom Owner.** Claude schreibt
keine Mails, eröffnet keine Issues und postet in nextcloud-Repositories nie selbst (Projektregel).
Der Text liegt hier als Vorlage, deutsch zuerst, danach die englische Fassung für die Einreichung.

Stand: 2026-12-12, Plan 02-26 (Lückenpunkt L-02-01), Risiko AR-02-01, Threat T-02-05.

---

## Sachlage

Jede ExApp aus dem offiziellen Skeleton läuft im Container als nicht privilegierter Nutzer mit der
uid 10001. Auf einem Server mit mehreren ExApps teilen sich damit mehrere Anwendungen dieselbe
reale uid: in unserem Fall Findling (Suche), Audio & Video Search und PII Redaction.

Unsere App startet für jede Arbeit an einer fremden Datei einen Kindprozess in einer eigenen
Prozessgruppe, mit rlimits, Landlock und seccomp (Datei
`backend/src/pii_redaction_backend/sandbox/profiles.py`). Eine Grenze fehlt dabei bewusst:
`RLIMIT_NPROC`. Der Kernel zählt diese Grenze je realer uid über den ganzen Host, nicht je
Container und nicht je Prozessbaum. Eine Grenze, die für ein Kind unserer App gedacht ist, würde
deshalb Kindprozesse der anderen Apps derselben uid zufällig scheitern lassen. Wir setzen sie
darum nicht und halten das als bewusst getragenes Risiko fest.

Die Folge: ein übernommener Parser (LibreOffice, MuPDF, Tesseract) kann in seinem Zeitfenster
beliebig viele Nachfahren erzeugen und die Prozess- und Speicherbudgets der uid 10001 erschöpfen.
Betroffen sind dann auch die anderen Apps dieser uid.

## Was wir gemessen haben

Alle Zahlen stammen aus unserem CI auf amd64 und arm64, im Container neben dem echten Server.

- Lauf 46288391893 (SHA 794f015): je 1000 Kinder in den Jails von `detect` und `soffice`
  gegabelt, `forked=1000`, kein fork-Fehler, Spitze der Prozessgruppe 1001 Prozesse. Der
  Gruppen-Kill (`killpg(SIGKILL)` plus `waitpid(-pgid)`) räumt vollständig: 0 Reste, 0 Zombies.
  Allein das Fenster bis dahin ist zu groß, denn es endet erst an der Wanduhr des Profils: 60 s,
  120 s oder 1800 s. Gemessene Dauer 20149 bis 20187 ms bei einer Testwanduhr von 20 s.
- Lauf 48768717475 (SHA f34a52d): kein Nachfahre verlässt die Gruppe. Der seccomp-Filter jedes
  Profils verweigert `setsid()` und `setpgid()` mit EPERM, gemessen `escaped=0` auf beiden
  Architekturen.
- Plan 02-26 (dieser Plan): ein Wächter im Elternprozess zählt die Prozessgruppe des laufenden
  Kindes und löst den Gruppen-Kill aus, sobald sie eine Schwelle überschreitet. Gemessen in
  Lauf 48994039492 (SHA cfd34d90, amd64 und arm64): dieselbe Flut von 1000 Kindern endet jetzt
  133 bis 317 ms nach dem Überschreiten der Schwelle (amd64 detect 243/271 ms bei Gruppenspitze
  910, soffice 133/239 ms bei 981; arm64 detect 212/306 ms bei 739, soffice 211/317 ms bei 718;
  je kill_ms_log/kill_ms_sampler), statt bisher gut 20 s an der Wanduhr; 0 Reste, 0 Zombies,
  Herzschlag des Servers während der Flut 7 bis 11 ms. Das Tor von unter 2 s ist damit auf
  beiden Architekturen erfüllt. Im Normalbetrieb löst der Wächter nie aus (echte Korpusdatei
  über den vollen Produktweg, l_02_01_product_watch), und die Empfindlichkeitskontrolle
  (Schwelle 0 nur für soffice) feuert in derselben Messung (l_02_01_sensitivity,
  reason=render_failed). Alle Schlüssel unverändert in 02-MEASUREMENTS.json, Abschnitt
  l_02_01_measure.

## Was wir selbst schon tun

- eigene Prozessgruppe je Kind (`start_new_session`), Gruppen-Kill und Einsammeln nach jedem Kind,
  Server als Subreaper
- seccomp-Sperre von `setsid()` und `setpgid()`, damit kein Nachfahre die Gruppe verlässt
- `RLIMIT_CPU` (Wanduhr plus Rand), `RLIMIT_AS` (außer für den Torch-Prozess), `RLIMIT_FSIZE`,
  `RLIMIT_NOFILE`, Kerngröße 0
- harte Wanduhr je Profil, ein Auftrag zur Zeit, Speicher-Wächter vor dem Start
- seit Plan 02-26: der Wächter der Prozessgruppe im Elternprozess, der bei Überschreitung sofort
  den Gruppen-Kill auslöst

Eine Grenze bleibt, die ein Wächter im Elternprozess nicht schließen kann: eine Gabel-und-Ende-
Kette, bei der jedes Kind sofort endet und vom Elternprozess eingesammelt wird. Die Gruppe bleibt
dabei klein, der Wächter sieht nichts, und nur `RLIMIT_CPU` und die Wanduhr begrenzen den Schaden.
Genau dafür brauchen wir eine Grenze, die der Kernel zieht, und keine, die ein Prozess beobachtet.

## Bitte

Zwei Wege, beide würden das Problem an der Wurzel lösen. Der erste ist uns lieber.

1. **Eine eigene uid je ExApp.** Dann wirkt `RLIMIT_NPROC` nur innerhalb einer App, und jede App
   kann ihre Kindprozesse selbst begrenzen, ohne die Nachbarn zu treffen.
2. **Ein `pids.max` der cgroup je Container**, das AppAPI oder HaRP beim Start setzt (cgroup v2,
   `pids.max` im Container-cgroup), wahlweise mit einem Standardwert und einer Angabe in
   `info.xml` oder im Deployment-Daemon. Dann begrenzt der Kernel die Gesamtzahl der Prozesse
   eines Containers, unabhängig von der uid.

Wenn beides nicht in Frage kommt, hilft uns schon eine klare Aussage, dass die uid 10001 auf
Dauer geteilt bleibt: dann dokumentieren wir die Restwirkung weiter als getragenes Risiko.

---

## English version (for the upstream issue or mail)

### Situation

Every ExApp built from the official skeleton runs as the unprivileged user with uid 10001 inside
its container. On a server with several ExApps, several applications therefore share the same real
uid: in our case a search app, an audio and video search app, and a PII redaction app.

For every piece of work on an untrusted document our app starts a child process in its own process
group, with rlimits, Landlock and seccomp. One limit is left out on purpose: `RLIMIT_NPROC`. The
kernel counts that limit per real uid across the whole host, not per container and not per process
tree. A limit meant for one child of our app would therefore make children of the other apps with
the same uid fail at random, so we do not set it.

As a result, a parser that has been taken over (LibreOffice, MuPDF, Tesseract) can fork without
end inside its time window and exhaust the process and memory budget of uid 10001. The other apps
of that uid are then affected as well.

### What we measured

All numbers come from our CI on amd64 and arm64, inside the container, next to the real server.

- Run 46288391893 (SHA 794f015): 1000 children forked inside the jails of our `detect` and
  `soffice` profiles, `forked=1000`, no fork error, peak process group 1001 processes. The group
  kill (`killpg(SIGKILL)` plus `waitpid(-pgid)`) cleans up completely: 0 leftovers, 0 zombies. The
  problem is the window before it, because it only ends at the wall clock of the profile: 60 s,
  120 s or 1800 s. Measured 20149 to 20187 ms with a test wall clock of 20 s.
- Run 48768717475 (SHA f34a52d): no descendant leaves the group. The seccomp filter of every
  profile refuses `setsid()` and `setpgid()` with EPERM, measured `escaped=0` on both
  architectures.
- Our plan 02-26: a watcher in the parent process counts the process group of the running child
  and triggers the group kill as soon as it passes a threshold. The measured values of both
  architectures will be added here once the CI run is in (gate: under 2 s from passing the
  threshold to the end of the child, instead of the 20 s we measure today).
  Measured values: open, to be filled in after the approved run.

### What we already do ourselves

A process group per child with a group kill and a reaper, the seccomp refusal of `setsid()` and
`setpgid()`, `RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE`, core size 0, a hard wall
clock per profile, one job at a time, a memory guard before the start, and since plan 02-26 the
process group watcher described above.

One limit remains that a watcher in the parent cannot close: a fork and exit chain where every
child ends at once and is reaped by its parent. The group stays small, the watcher sees nothing,
and only `RLIMIT_CPU` and the wall clock bound the damage. That is exactly the case where we need
a limit drawn by the kernel instead of one observed by a process.

### Request

Two ways, both would solve this at the root. We would prefer the first.

1. **A separate uid per ExApp.** `RLIMIT_NPROC` would then act inside one app only, and every app
   could bound its own children without hurting its neighbours.
2. **A `pids.max` of the container cgroup**, set by AppAPI or HaRP at start (cgroup v2, `pids.max`
   of the container cgroup), optionally with a default value and a declaration in `info.xml` or in
   the deploy daemon. The kernel would then bound the number of processes of a container,
   independent of the uid.

If neither is an option, a clear statement that uid 10001 stays shared would already help us: we
would then keep documenting the remaining exposure as an accepted risk.
