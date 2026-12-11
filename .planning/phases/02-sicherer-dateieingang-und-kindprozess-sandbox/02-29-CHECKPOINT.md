# Plan 02-29: angehalten an Task 2 (Owner-Entscheid)

**Stand:** 2026-12-11. Plan NICHT abgeschlossen. Dies ist keine SUMMARY, sondern die Uebergabe
an den Fortsetzungsagenten. Die SUMMARY entsteht erst, wenn Task 3 fertig ist.

## Fortschritt

| Task | Name | Typ | Status | Commit |
|---|---|---|---|---|
| 1 | Grund protection_missing in die geschlossenen Listen, Texte entwerfen | auto | erledigt | 33b8bf0 |
| 2 | Owner gibt Texte und PDF-Weg frei | checkpoint:decision | offen, blockiert | - |
| 3 | Fail-closed-Tor im Runner, Karte, Admin-Satz, Tests | auto | nicht begonnen | - |

Task 1 lokal gruen: `pytest tests/test_model.py tests/test_php_schema.py tests/test_playwright_contract.py`
(49 bestanden), `pytest tests/test_php_gates.py tests/test_trilingual.py` (74 bestanden),
`ruff check --no-cache .` ohne Befund.

## Selbst nachgeprueft, nicht aus dem Plan uebernommen

Die drei Begruendungen des PDF-Wegs stehen so im Plan. Zwei davon sind in dieser Sitzung am
Code geprueft, eine ist eine Bewertung:

1. **Belegt.** `backend/src/pii_redaction_backend/runner/runner.py:432` verzweigt
   `if job.expected == "pdf":` und setzt `pdf = source`; der `else`-Zweig ab Zeile 436 ruft
   `self._sanitize(...)` und ab Zeile 443 `self._soffice(...)`. Der PDF-Weg startet LibreOffice
   also nie. (Der Plan nennt 430-443, die Verzweigung beginnt tatsaechlich in Zeile 432.)
2. **Belegt.** `backend/src/pii_redaction_backend/sandbox/probe.py` liefert `SandboxState` mit
   `seccomp`, `landlock`, `landlock_abi`, `jail` und `current()`, das vor der ersten Probe `None`
   gibt. `main.py:121` ruft `probe.run()` im Lifespan, bevor der Runner startet; `None` kann im
   Betrieb also nicht auftreten, fail closed darauf ist trotzdem richtig.
3. **Bewertung, nicht gemessen.** Dass die Angriffsflaeche von PyMuPDF und pikepdf um
   Groessenordnungen kleiner ist als die von LibreOffice, ist nicht gemessen und in diesem Plan
   auch nicht messbar. Es ist ein Urteil, das der Owner mit entscheidet.

**Wichtige Ehrlichkeit zur Vorlage:** "PDF laeuft weiter" heisst nicht "PDF laeuft ohne
Kindprozess". Der PDF-Weg laesst die Datei weiterhin von zwei Kindern lesen, dem
`precheck`-Kind (`runner.py:508-515`) und dem `render`-Kind (`runner.py:445-447`, PyMuPDF).
Fehlt seccomp, fehlt auch diesen beiden Kindern die Netzsperre. Option `pdf-offen` schliesst
also die grosse Flaeche LibreOffice und laesst die kleine Flaeche der gepinnten
Python-Bibliotheken offen. Genau dieser Teil bleibt die akzeptierte Restwirkung von AR-02-02
(im Plan als T-02-72 mit Disposition accept geführt).

## Vorlage fuer den Owner: drei Fragen

### Frage 1: Texte so freigeben?

Neu, Gruppe 7 an der Dateikarte (Grund `protection_missing`):

| Zeile | DE und de_DE | EN (Quelltext, Katalogschluessel) | FR |
|---|---|---|---|
| Titel | Word- und ODT-Dateien lassen sich auf diesem Server nicht analysieren | Word and ODT files cannot be analysed on this server | Les fichiers Word et ODT ne peuvent pas être analysés sur ce serveur |
| Abhilfe | Ein Schutz für die Umwandlung fehlt. Das Dokument als PDF speichern und diese Datei analysieren, oder die Verwaltung informieren. | A protection for the conversion is missing. Save the document as PDF and analyse that file, or tell your administrators. | Une protection pour la conversion est absente. Enregistrez le document en PDF et analysez ce fichier, ou informez votre administration. |

Geaendert, Gruppe 6 im Admin-Bereich (erster Satz bleibt wortgleich, nur der zweite Satz wechselt
von "Analysen laufen mit geminderter Schutzwirkung"):

| Zeile | DE und de_DE | EN (Quelltext) | FR |
|---|---|---|---|
| `seccomp` | Netzsperre für Hilfsprozesse nicht verfügbar (seccomp). Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung. | Network block for helper processes not available (seccomp). Word and ODT files are not analysed; PDF files run with reduced protection. | Blocage réseau des processus auxiliaires indisponible (seccomp). Les fichiers Word et ODT ne sont pas analysés, les PDF fonctionnent avec une protection réduite. |
| `landlock` | Dateizugriffssperre für Hilfsprozesse nicht verfügbar (Landlock). Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung. | File access restriction for helper processes not available (Landlock). Word and ODT files are not analysed; PDF files run with reduced protection. | Restriction d'accès aux fichiers des processus auxiliaires indisponible (Landlock). Les fichiers Word et ODT ne sont pas analysés, les PDF fonctionnent avec une protection réduite. |

Der Nutzertext nennt kein Kuerzel und keinen Hostzustand (T-02-71); seccomp und Landlock stehen
nur im Admin-Satz. Die Abhilfe-Zeile zu seccomp und landlock bleibt unveraendert.

### Frage 2: Bleibt der PDF-Weg offen?

| Option | Wirkung | Preis |
|---|---|---|
| `pdf-offen` (Empfehlung) | PDF wird weiter analysiert, DOCX und ODT abgelehnt | Restwirkung des PDF-Wegs bleibt akzeptiert (precheck- und render-Kind ohne Netzsperre) |
| `alles-zu` | kein Restrisiko | App auf so einem Host vollstaendig unbenutzbar, auch fuer den Hauptweg PDF |

### Frage 3: Soll `protection_missing` benachrichtigen?

| Option | Wirkung | Preis |
|---|---|---|
| `nur-karte` (Vorschlag des Plans) | keine Meldung bei jedem Versuch, gleiche Linie wie die uebrigen Vorpruefungs-Urteile (D-02-02) | der Nutzer erfaehrt es nur, wenn er die Pruefseite oeffnet |
| `benachrichtigen` | der Nutzer erfaehrt sofort, dass nur die Verwaltung helfen kann | bei jedem Versuch eine Meldung |

Abwaegung: `protection_missing` ist anders als die uebrigen Vorpruefungs-Urteile kein Urteil
ueber die Datei, sondern ueber den Host, und nur die Verwaltung kann es beheben. Plan 02-31
entscheidet den verwandten Fall `protection_broken` absichtlich anders (dort benachrichtigt der
Auftrag, weil er ein Fehler ist).

## Was Task 3 je nach Antwort tut

- `pdf-offen`: Tor im Runner prueft `job.expected != "pdf"` zusaetzlich zum Schutzzustand.
- `alles-zu`: Tor ohne Formatpruefung, und der zweite Satz der Admin-Zeilen muss neu getextet
  und erneut freigegeben werden (der entworfene Satz nennt ausdruecklich, dass PDF weiterlaeuft).
- `nur-karte`: alles aus Task 1 bleibt, der Kommentar an `isPrecheckRefusal()` haelt die Linie
  mit Datum fest.
- `benachrichtigen`: `self::ProtectionMissing` verlaesst `isPrecheckRefusal()` in
  `php/lib/Model/Reason.php` und wandert in `php/tests/Unit/ModelTest.php` aus der ersten in die
  zweite literale Liste (je eine Zeile).

## Vom Fortsetzungsagenten noch zu tun

1. Antwort des Owners woertlich mit Datum unter "Freigabe" in `02-TEXTS.md` eintragen und die
   Zeile "Entwurf 2026-12-11, Freigabe offen" an Gruppe 7 entfernen.
2. Task 3 vollstaendig nach Plan, dann `02-29-SUMMARY.md` schreiben und diese Datei loeschen.
3. Offen vorgemerkt (in Task 3 mitzuerledigen, da D-02-11 ersetzt wird): die Kommentare
   `backend/src/pii_redaction_backend/main.py:119-120` ("A missing layer does not stop the start
   (D-02-05, D-02-11)") und der Modul-Docstring von `sandbox/probe.py` nennen D-02-11 noch als
   geltend. Beide Stellen muessen auf den neuen Stand gebracht werden, sonst liest ein Pruefer
   den ersetzten Entscheid als gueltig.
