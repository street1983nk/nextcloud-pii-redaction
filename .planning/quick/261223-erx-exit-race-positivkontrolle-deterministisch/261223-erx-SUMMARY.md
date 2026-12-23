---
phase: quick-261223-erx
plan: 01
subsystem: testing
tags: [groupwatch, exit-race, arm64, flake, positive-control, barrier]
status: complete

requires:
  - phase: quick-261222-owa
    provides: "Die drei exit-Messungen in test_container_groupwatch.py, darunter l_02_01_exit_race mit exit_race_problems"
  - phase: quick-261223-kxs
    provides: "group_size mit AT_ENTRY (PermissionError am Mitglied ist Sichtverlust), der Verdaechtige dieses Befunds"
provides:
  - "Beleg: der rote arm64-Lauf 51309656625 (l_02_01_exit_race, no count saw a living leader) ist das verpasste Zeitfenster der Positivkontrolle, keine Regression von quick 261223-kxs"
  - "Die Positivkontrollen der exit-race-Messung sind deterministisch: ein gehaltener Leader (cat) endet erst, wenn eine Zaehlung ihn lebend sah, und bleibt beobachtet, bis eine ihn weg sah (Barriere _until_seen ueber ExitRace.tally, Felder sync_live_ms/sync_gone_ms)"
  - "Deterministische Nachstellung des CI-Bilds als Unit-Test mit dem echten group_size, laeuft auf jeder Plattform"
affects: [sandbox.yml, 02-26, quick-261222-owa]

actuals:
  tokens: 5800
  tasks: 1
  commits: 2
plan_head_before: af3ac2392576c2327353096af3ef4269c7ade0f0
plan_head_after: f291405a4a051f89cdcb6a0dd87e4bcd6186b2f5

tech-stack:
  added: []
  patterns:
    - "Eine Positivkontrolle darf nie am Tempo des Runners haengen: was die Kontrolle beweisen soll (der Zaehler zaehlt), wird synchronisiert erzwungen; was gemessen werden soll (das Rennen), bleibt dem Zufall"
    - "Ein Fix an einer Messung weicht nie die Schwelle auf und streicht nie die Kontrolle; er macht die Kontrolle erfuellbar"

key-files:
  created:
    - ".planning/quick/261223-erx-exit-race-positivkontrolle-deterministisch/MESSUNGEN.md"
  modified:
    - "backend/tests/test_container_groupwatch.py"
    - "backend/tests/test_groupwatch.py"

decisions:
  - "Ursache des roten arm64-Laufs ist das Zeitfenster, nicht kxs: belegt ueber lost=- (die kxs-Pfade stuenden in lost), die unveraenderte Zaehlrate und die deterministische Nachstellung; live=2 am Morgen heisst bei Erwartung 2 sind 0 Treffer mit 13,5 Prozent zu erwarten"
  - "Synchronisation statt Schwelle: der gehaltene Leader macht live>=1 zur Folge von Kausalitaet (stdin schliesst erst nach der gesehenen Zaehlung), nicht von Glueck"
---

# Quick 261223-erx: exit-race-Positivkontrolle deterministisch, Zusammenfassung

Der einzige rote Test des arm64-Sandbox-Laufs 51309656625 (l_02_01_exit_race,
"no count saw a living leader" bei 112620 Zaehlungen, alle gone, lost=-) war das
verpasste Lebensfenster der kurzen /bin/true-Kinder auf einem langsamen Runner,
keine Regression der kxs-Aenderungen an group_size. Die Positivkontrollen der
Messung haengen jetzt an einem gehaltenen Leader hinter einer Barriere und sind
deterministisch; das gemessene Rennen und der Richter exit_race_problems sind
unveraendert.

## Beleg der Ursache

1. Code-Lesung: 8bf8ee3 aendert nur Fehlerpfade (PermissionError am Mitglied,
   killpg-EPERM). Jeder dieser Pfade stuende als lost/entry/... in der Messzeile;
   der rote Lauf traegt lost=-. Die Klassifikation eines lebenden Leaders ist
   unveraendert, die Zaehlrate (ca. 56000/s) auch.
2. Deterministische Nachstellung (test_the_red_arm64_run_is_the_missed_window_...):
   Zaehlungen mit dem echten group_size nur neben dem eingesammelten Leader
   ergeben exakt das CI-Bild samt Richterspruch; der kxs-Pfad ergibt stattdessen
   lost/entry/PermissionError/13.
3. Statistik: arm64 stand am Morgen (vor kxs) bei live=2; bei Erwartung 2 ist ein
   Lauf mit 0 Treffern mit 13,5 Prozent Wahrscheinlichkeit zu erwarten.

## Fix

test_l_02_01_a_child_that_ends_is_never_a_loss_of_sight_for_the_count haelt vor dem
Rennen einen cat-Leader: stdin schliesst erst, wenn _until_seen die Antwort live im
Zaehlwerk sah, und der Leader bleibt der beobachtete pid, bis eine Zaehlung ihn weg
sah. Beide Wartezeiten stehen als sync_live_ms/sync_gone_ms in der Messzeile. Die
Kontrolle "no count saw a living leader" steht unveraendert; live=0 kann jetzt nur
noch heissen, dass der Zaehl-Thread nicht zaehlt.

## Messwerte

Rot vorher 3 Faelle (tally, zwei Barriere-Tests), Mutanten M1 (Barriere leer) und
M2 (Kontrolle gestrichen) getoetet. Vollsuite 4551 passed, 378 skipped, Exit 0
(Basis 4547/378 plus 4 neue). ruff, ruff format, pyright basic, vulture gruen;
check_manifest --strict unveraendert 29/0/1. Details in MESSUNGEN.md.

## Offen

Der gehaertete Containertest konnte lokal nicht laufen (kein Linux ohne Docker);
der Beleg am echten Kernel (arm64 und amd64 gruen mit sync_live_ms in der Zeile)
steht mit dem naechsten Sandbox-Lauf aus.

## Selbstpruefung: BESTANDEN

- f291405 im Branch (nach Rebase auf af3ac23, gliner2 2.2.0 kam waehrend der Arbeit
  auf main), zwei Testdateien geaendert (121 Zeilen plus, 5 minus)
- MESSUNGEN.md vorhanden, Vollsuite-Zahl nachgetragen; alle Tore nach dem Rebase
  auf der neuen Basis wiederholt (Ergebnis in MESSUNGEN.md, Abschnitt 6)
