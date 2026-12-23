# Messprotokoll Quick 261223-erx: der rote arm64-Lauf von l_02_01_exit_race

Alle lokalen Läufe: Windows, Python 3.13.13, venv des Hauptcheckouts, PYTHONPATH auf den
Worktree-src (belegt: `groupwatch.__file__` zeigte auf den Worktree). Basis 758f818.
Kein Linux lokal verfügbar (einzige WSL-Distro ist docker-desktop, Docker war tabu),
der Containertest selbst konnte lokal nicht laufen; die Nachstellung läuft mit dem
echten `group_size` und dem echten `ExitRace` gegen den gemachten /proc-Baum der
Unit-Tests und ist deterministisch.

## 1. Ausgangsbefund (CI, nicht lokal)

Sandbox-Lauf 51309656625, arm64, Basis 9f48d4d, einziger roter Test von 292:

    AR-MEASURE ar=L-02-01 key=l_02_01_exit_race children=137 exit_codes=0x137
        counts=112620 live=0 gone=112620 lost=-

`exit_race_problems(...) == []` scheiterte mit `no count saw a living leader`.
Derselbe Lauf auf amd64 grün. Am Morgen desselben Tages (Basis e712b49, vor
quick 261223-kxs) war arm64 grün mit live=2 (Angabe der Hauptsitzung).

## 2. Code-Lesung: warum die kxs-Pfade diesen Lauf nicht erzeugt haben können

Commit 8bf8ee3 (quick 261223-kxs) hat an `group_size` genau zwei Dinge geändert:

1. `except PermissionError` am stat eines Mitglieds: liefert `SightLost(AT_ENTRY, ...)`.
   Jede solche Antwort stünde in der Messzeile unter `lost` als
   `lost/entry/PermissionError/<errno>`. Der rote Lauf trägt `lost=-`: dieser Pfad
   hat nie gefeuert.
2. `_kill_group` unterdrückt killpg-EPERM: läuft in diesem Test gar nicht
   (der Test ruft `race.size` direkt, keine Wache, kein kill).

Die Klassifikation eines LEBENDEN Leaders (stat-Lesung gelingt, Zählung >= 1, Antwort
`live`) ist unverändert; die Klassifikation eines eingesammelten Leaders (ESRCH an der
Lesung oder ENOENT am Öffnen plus Kernel-Frage) ebenso. Alle 112620 Antworten des
roten Laufs waren das ehrliche `gone` eines schon eingesammelten Leaders. Der neue
except-Zweig kostet nichts, solange er nicht feuert; 112620 Zählungen in rund 2 s
(ca. 56000/s) zeigen eine Zählschleife, die nicht langsamer geworden ist.

Folgerung: Das Fenster (die Zählung muss das kurze Leben eines /bin/true-Kindes
zwischen Popen-Rückkehr und wait-Einsammeln treffen) wurde nie getroffen. Das ist
Läufer-Tempo, keine kxs-Regression. live=2 am Morgen heißt: die Positivkontrolle hing
schon vorher an 2 Treffern unter zehntausenden Zählungen; bei einer Erwartung von
lambda = 2 ist ein Lauf mit 0 Treffern mit e^-2 = 13,5 % Wahrscheinlichkeit zu
erwarten, ganz ohne Code-Änderung.

## 3. Deterministische Nachstellung (roter Befund als Test, läuft überall)

`test_the_red_arm64_run_is_the_missed_window_and_no_path_of_the_entry_fix`
(backend/tests/test_groupwatch.py): 137 Zählungen mit dem echten `group_size`, jede
erst nach dem Einsammeln des Leaders (ENOENT am Eintrag, Kernel-Frage sagt weg).
Ergebnis exakt das CI-Bild: alle Antworten `gone`, `lost=-`, `enoent=137`, und
`exit_race_problems` nennt genau `no count saw a living leader`. Gegenprobe im selben
Test: der kxs-Pfad (EACCES am Mitglied 101) steht als
`lost/entry/PermissionError/13` in `lost` und kann einen Lauf mit `lost=-` nicht
erzeugt haben.

## 4. Rote Tests zuerst (vor der Barriere)

Lauf der vier neuen Tests vor der Implementierung (Scratch-Protokoll
red_before_fix.txt):

    FAILED test_the_tally_is_read_under_its_lock_for_the_barrier (AttributeError: 'ExitRace' object has no attribute 'tally')
    FAILED test_the_barrier_returns_only_once_a_count_has_answered (kein _until_seen)
    FAILED test_the_barrier_gives_up_at_its_deadline_and_names_the_missing_answer (kein _until_seen)
    3 failed, 1 passed (die Nachstellung aus Abschnitt 3 nutzt nur Bestandscode)

Nach der Implementierung: 78 passed, 1 skipped (vorher Basis: 74 passed, 1 skipped).

## 5. Mutationen am geänderten Messaufbau

| Mutant | Änderung | Ergebnis |
|---|---|---|
| M1 Synchronisation entfernt | `_until_seen` kehrt sofort zurück (keine Schleife, keine Prüfung) | 2 failed: beide Barriere-Tests rot (mutant_m1.txt) |
| M2 Kontrolle entfernt | Zweig `no count saw a living leader` aus `exit_race_problems` gestrichen | 2 failed: der Richter-Test und die Nachstellung aus Abschnitt 3 rot (mutant_m2.txt) |

Beide Mutanten getötet, beide zurückgenommen, danach wieder 78 passed, 1 skipped.

## 6. Tore (Basis 758f818 plus diese Änderung)

| Tor | Ergebnis |
|---|---|
| ruff check backend, ../scripts, ../ci | All checks passed |
| ruff format --check | 230 und 37 Dateien unverändert |
| pyright basic (PYRIGHT_PYTHON_FORCE_VERSION=latest, Interpreter des venv) | 0 errors, 0 warnings |
| vulture | Exit 0 |
| check_manifest --strict vorher | entries=29 findings=0 open=1 (Exit 1, bekannter offener Z07) |
| check_manifest --strict nachher | entries=29 findings=0 open=1 (unverändert, kein Zoo-Eingriff) |
| Vollsuite vorher (Erwartung der Hauptsitzung auf 758f818) | 4547 passed, 378 skipped |
| Vollsuite nachher | 4551 passed, 378 skipped, Exit 0 in 273 s (4547 der Basis plus 4 neue Tests; 3 Warnungen sind vorbestehende CrossFindings der Zoo-Tests, nicht dieser Bereich) |

## 6b. Wiederholung nach dem Rebase

Waehrend der Arbeit kam auf main quick 261223-g2b an (gliner2 2.2.0, f87c6fa und
af3ac23); die beiden erx-Commits wurden konfliktfrei auf af3ac23 rebast (neue SHAs
f291405 und darauf der Doku-Commit). Alle Tore auf der neuen Basis wiederholt:

| Tor | Ergebnis |
|---|---|
| Vollsuite | 4551 passed, 378 skipped, Exit 0 in 257 s (dieselben 3 vorbestehenden Zoo-Warnungen) |
| ruff check backend, ../scripts, ../ci | All checks passed |
| ruff format --check | 267 Dateien unverändert |
| pyright basic | 0 errors, 0 warnings |
| vulture | Exit 0 |
| check_manifest --strict | entries=29 findings=0 open=1 (unverändert) |

## 7. Was lokal nicht belegbar war

Der gehärtete Containertest `test_l_02_01_a_child_that_ends_is_never_a_loss_of_sight_for_the_count`
selbst (Marker container+linux) konnte ohne Linux nicht laufen. Sein deterministischer
Kern (die Barriere wartet, der gehaltene Leader endet erst nach der ersten gesehenen
Zählung) ist über die Unit-Tests der Barriere belegt; der Beleg am echten Kernel steht
mit dem nächsten Sandbox-Lauf aus.
