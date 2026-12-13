# Phase 2: Texte zur Freigabe (D-02-03)

Entwurf vom 2026-11-16. Alle neuen nutzersichtbaren Texte der Phase 2, Deutsch zuerst gedacht, Schlüssel = englischer Quelltext in `t('pii_redaction', ...)`.

Regeln für den Entwurf:

- Ton wie Phase 1: Titel kurz ohne Punkt, darunter ein Abhilfe-Satz (D-02-01). Deutsch unpersönlich im Infinitiv ("Die Datei neu analysieren."), Französisch mit "vous" im Imperativ.
- `de` und `de_DE` sind in Phase 1 wortgleich (Infinitiv passt zu Du- und Sie-Form). Der Entwurf hält das bei; die Spalte de_DE ist daher gleich DE.
- Texte nennen nur den Grund aus der geschlossenen Liste, nie Dateiname, Pfad oder Inhalt (T-02-33).
- Keine Benachrichtigung je Ablehnung (D-02-02); der Grund steht nur an der Dateikarte, beim Start zusätzlich im Toast.
- Keine Statuscodes, keine Kürzel wie ZIP, XML, DOCTYPE im Nutzertext. Fachwörter nur im Admin-Text in Klammern.
- Französisch: U+00A0 vor `: ; ? !`.

## Gruppe 1: Ablehnungsgründe an der Dateikarte (`failure()` in ReviewPlaceholder.vue)

Je Grund zwei Zeilen: T = Titel, A = Abhilfe-Satz.

| Grund / Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `e2e_encrypted` T | The file is end-to-end encrypted | Die Datei ist Ende-zu-Ende-verschlüsselt | Die Datei ist Ende-zu-Ende-verschlüsselt | Le fichier est chiffré de bout en bout |
| `e2e_encrypted` A | The server cannot read it. If it may be stored unencrypted, analyse a copy from a normal folder. | Der Server kann sie nicht lesen. Darf sie unverschlüsselt liegen, eine Kopie aus einem normalen Ordner analysieren. | Der Server kann sie nicht lesen. Darf sie unverschlüsselt liegen, eine Kopie aus einem normalen Ordner analysieren. | Le serveur ne peut pas le lire. S'il peut être stocké sans chiffrement, analysez une copie placée dans un dossier normal. |
| `encrypted_pdf` T | The PDF is password-protected | Die PDF ist passwortgeschützt | Die PDF ist passwortgeschützt | Le PDF est protégé par un mot de passe |
| `encrypted_pdf` A | Remove the password and analyse the file again. | Das Passwort entfernen und die Datei neu analysieren. | Das Passwort entfernen und die Datei neu analysieren. | Supprimez le mot de passe et relancez l'analyse. |
| `encrypted_document` T | The document is password-protected | Das Dokument ist passwortgeschützt | Das Dokument ist passwortgeschützt | Le document est protégé par un mot de passe |
| `encrypted_document` A | Save it without a password and analyse the file again. | Ohne Passwort speichern und die Datei neu analysieren. | Ohne Passwort speichern und die Datei neu analysieren. | Enregistrez‑le sans mot de passe et relancez l'analyse. |
| `wrong_type` T | The content does not match the file type | Der Inhalt passt nicht zum Dateityp | Der Inhalt passt nicht zum Dateityp | Le contenu ne correspond pas au type de fichier |
| `wrong_type` A | Save the file again as PDF, DOCX or ODT and analyse that. | Die Datei neu als PDF, DOCX oder ODT speichern und diese analysieren. | Die Datei neu als PDF, DOCX oder ODT speichern und diese analysieren. | Enregistrez à nouveau le fichier en PDF, DOCX ou ODT et analysez celui‑ci. |
| `damaged` T | The file is damaged | Die Datei ist beschädigt | Die Datei ist beschädigt | Le fichier est endommagé |
| `damaged` A | Open it in the original program, save it again and analyse that. | Im ursprünglichen Programm öffnen, neu speichern und diese analysieren. | Im ursprünglichen Programm öffnen, neu speichern und diese analysieren. | Ouvrez‑le dans son application d'origine, enregistrez‑le à nouveau et analysez celui‑ci. |
| `too_large` T | The file is too large to analyse | Die Datei ist zu groß für die Analyse | Die Datei ist zu groß für die Analyse | Le fichier est trop volumineux pour l'analyse |
| `too_large` A | It exceeds a safety limit. Split it into smaller files or reduce the images. | Sie überschreitet eine Sicherheitsgrenze. In kleinere Dateien aufteilen oder die Bilder verkleinern. | Sie überschreitet eine Sicherheitsgrenze. In kleinere Dateien aufteilen oder die Bilder verkleinern. | Il dépasse une limite de sécurité. Divisez‑le en fichiers plus petits ou réduisez les images. |
| `render_timeout` T (Quick 261128-st4) | The document is too complex to convert | Das Dokument ist zu aufwendig für die Umwandlung | Das Dokument ist zu aufwendig für die Umwandlung | Le document est trop complexe pour la conversion |
| `render_timeout` A (Quick 261128-st4, Quick 261129-daj) | Save it as PDF, upload it and check again. | Als PDF speichern, hochladen und erneut prüfen. | Als PDF speichern, hochladen und erneut prüfen. | Enregistrez‑le en PDF, téléversez‑le et relancez l'analyse. |
| `too_many_pages` T | The document has more than 300 pages | Das Dokument hat mehr als 300 Seiten | Das Dokument hat mehr als 300 Seiten | Le document compte plus de 300 pages |
| `too_many_pages` A | Split it into parts of at most 300 pages and analyse each part. | In Teile mit höchstens 300 Seiten aufteilen und jeden Teil analysieren. | In Teile mit höchstens 300 Seiten aufteilen und jeden Teil analysieren. | Divisez‑le en parties de 300 pages au maximum et analysez chaque partie. |
| `unsafe_content` T | The file contains unsafe parts | Die Datei enthält unsichere Bestandteile | Die Datei enthält unsichere Bestandteile | Le fichier contient des éléments dangereux |
| `unsafe_content` A | It was not analysed, for protection. Save it as PDF in the original program and analyse that. | Zum Schutz wurde sie nicht analysiert. Im ursprünglichen Programm als PDF speichern und diese analysieren. | Zum Schutz wurde sie nicht analysiert. Im ursprünglichen Programm als PDF speichern und diese analysieren. | Par sécurité, il n'a pas été analysé. Enregistrez‑le en PDF dans son application d'origine et analysez celui‑ci. |
| `unsupported_format` T (besteht, geprüft) | Format not supported | Format nicht unterstützt | Format nicht unterstützt | Format non pris en charge |
| `unsupported_format` A (besteht, geprüft) | Only PDF, DOCX and ODT can be analysed. | Nur PDF, DOCX und ODT lassen sich analysieren. | Nur PDF, DOCX und ODT lassen sich analysieren. | Seuls les PDF, DOCX et ODT peuvent être analysés. |
| `signature_declined` T | Analysis cancelled | Analyse abgebrochen | Analyse abgebrochen | Analyse annulée |
| `signature_declined` A | The signed PDF was not analysed. To redact it, analyse it again and confirm the notice. | Die signierte PDF wurde nicht analysiert. Zum Schwärzen neu analysieren und den Hinweis bestätigen. | Die signierte PDF wurde nicht analysiert. Zum Schwärzen neu analysieren und den Hinweis bestätigen. | Le PDF signé n'a pas été analysé. Pour le caviarder, relancez l'analyse et confirmez l'avertissement. |

Hinweise:

- `too_large` und die Pixel-Vorprüfung (Owner 28.11.2026, Quick 261128-st4): Lehnt die Vorprüfung ein DOCX oder ODT wegen zu vieler Bildpixel ab, lautet der Grund `too_large` mit dem bestehenden Text oben, einen eigenen Pixel-Text gibt es nicht.
- `render_timeout` (Quick 261128-st4): LibreOffice wurde von seiner Zeit- oder CPU-Grenze gestoppt; der Fehler entsteht erst nach dem Start der Umwandlung und löst wie `render_failed` eine Benachrichtigung aus.
- `render_timeout` zweite Zeile (Owner-Abnahme 29.11.2026, Quick 261129-daj): neuer Wortlaut; im Französischen geschützte Bindestriche U+2011 in Enregistrez‑le und téléversez‑le, damit die Zeile bei 375 px nicht am Bindestrich bricht; Apostroph wie im übrigen Katalog ASCII.
- Französische Pronomen-Bindestriche (Owner 29.11.2026, Quick 261129-do6): Jeder Bindestrich zwischen Verb und Pronomen oder vor -ci und -là ist U+2011, damit keine Zeile mit einem abgetrennten Pronomen beginnt (Rechargez‑la, Enregistrez‑le, celui‑ci, Relancez‑la, alignez‑les, Ouvrez‑le, Divisez‑le); "peut-être" behält den normalen Bindestrich (Wortfuge, Umbruch liest sich normal); Apostroph bleibt ASCII.
- `unsupported_format`: bestehende Phase-1-Texte unverändert übernommen; Prüfung ergab keinen Änderungsbedarf.
- `too_many_pages`: Die Zahl 300 steht fest im Satz (feste Konstante nach D-02-07/D-02-08, kein Platzhalter), in Ziffern für bessere Lesbarkeit.
- Wortlaut "neu analysieren" statt "erneut starten" aus dem Beispiel D-02-01, damit der Ton zu den Phase-1-Texten passt ("Die Datei neu analysieren.").

## Gruppe 2: Start-Toast (`refusal()` in startToast.ts)

| Grund | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `e2e_encrypted` | End-to-end encrypted files cannot be analysed on the server. | Ende-zu-Ende-verschlüsselte Dateien lassen sich auf dem Server nicht analysieren. | Ende-zu-Ende-verschlüsselte Dateien lassen sich auf dem Server nicht analysieren. | Les fichiers chiffrés de bout en bout ne peuvent pas être analysés sur le serveur. |

Toast-Typ: Fehler, bleibt stehen bis zum Schließen (wie die übrigen Ablehnungen aus Phase 1).

## Gruppe 3: Signatur-Bestätigung an der Dateikarte (D-02-04, Status `confirm`)

| Ort | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Kartentitel | The PDF is signed | Die PDF ist signiert | Die PDF ist signiert | Le PDF est signé |
| Kartentext | The signature is lost when redacting. The original stays signed. Continue? | Die Signatur geht bei der Schwärzung verloren. Das Original bleibt signiert. Fortfahren? | Die Signatur geht bei der Schwärzung verloren. Das Original bleibt signiert. Fortfahren? | La signature est perdue lors du caviardage. L'original reste signé. Continuer ? |
| Knopf bestätigen | Continue | Fortfahren | Fortfahren | Continuer |
| Knopf abbrechen | Cancel | Abbrechen | Abbrechen | Annuler |
| Knopf während des Sendens | Saving… | Wird gespeichert… | Wird gespeichert… | Enregistrement… |
| Fehlerhinweis | The answer could not be saved. Try again. | Die Antwort ließ sich nicht speichern. Erneut versuchen. | Die Antwort ließ sich nicht speichern. Erneut versuchen. | La réponse n'a pas pu être enregistrée. Réessayez. |

Bestätigung und Hinweis stehen im Protokoll (JOB-05); dort keine Nutzertexte, nur feste Ereigniswörter.

## Gruppe 4: Makro-Hinweis an der Dateikarte (D-02-12)

| Ort | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Hinweis (Info) | Macros were removed for the analysis. The original stays unchanged. | Makros wurden für die Analyse entfernt. Das Original bleibt unverändert. | Makros wurden für die Analyse entfernt. Das Original bleibt unverändert. | Les macros ont été supprimées pour l'analyse. L'original reste inchangé. |

## Gruppe 5: Stufenzeile `checking` (`line` in ReviewPlaceholder.vue)

| Ort | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Titel | Checking the file | Datei wird geprüft | Datei wird geprüft | Vérification du fichier |
| Text | A safety check runs before the analysis. | Vor der Analyse läuft eine Sicherheitsprüfung. | Vor der Analyse läuft eine Sicherheitsprüfung. | Un contrôle de sécurité a lieu avant l'analyse. |

## Gruppe 6: Admin-Hinweis geminderter Schutz (D-02-11, Admin-Einstellungen)

Die Tabelle zeigt den am 2026-11-16 freigegebenen Stand. Für die Zeilen `seccomp` und `landlock` gilt seit dem 2026-12-11 die Neufassung darunter (L-02-02, am 2026-12-11 freigegeben); die Zeile `jail` und die beiden Abhilfe-Zeilen bleiben unverändert. Der Stand von 2026-11-16 bleibt zum Vergleich stehen, er ist nicht mehr im Code.

| Zeile (`data-layer`) | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `seccomp` | Network block for helper processes not available (seccomp). Analyses run with reduced protection. | Netzsperre für Hilfsprozesse nicht verfügbar (seccomp). Analysen laufen mit geminderter Schutzwirkung. | Netzsperre für Hilfsprozesse nicht verfügbar (seccomp). Analysen laufen mit geminderter Schutzwirkung. | Blocage réseau des processus auxiliaires indisponible (seccomp). Les analyses fonctionnent avec une protection réduite. |
| `landlock` | File access restriction for helper processes not available (Landlock). Analyses run with reduced protection. | Dateizugriffssperre für Hilfsprozesse nicht verfügbar (Landlock). Analysen laufen mit geminderter Schutzwirkung. | Dateizugriffssperre für Hilfsprozesse nicht verfügbar (Landlock). Analysen laufen mit geminderter Schutzwirkung. | Restriction d'accès aux fichiers des processus auxiliaires indisponible (Landlock). Les analyses fonctionnent avec une protection réduite. |
| `jail` | The protection layer for helper processes could not be loaded. Analyses fail until this is fixed. | Die Schutzschicht für Hilfsprozesse ließ sich nicht laden. Bis zur Behebung schlagen Analysen fehl. | Die Schutzschicht für Hilfsprozesse ließ sich nicht laden. Bis zur Behebung schlagen Analysen fehl. | La couche de protection des processus auxiliaires n'a pas pu être chargée. Les analyses échouent jusqu'à la correction. |
| Abhilfe zu `seccomp`/`landlock` | Run the container with seccomp and Landlock enabled (current Linux kernel, default security profile of the container runtime). | Den Container mit aktiviertem seccomp und Landlock betreiben (aktueller Linux-Kernel, Standard-Sicherheitsprofil der Container-Laufzeit). | Den Container mit aktiviertem seccomp und Landlock betreiben (aktueller Linux-Kernel, Standard-Sicherheitsprofil der Container-Laufzeit). | Exécutez le conteneur avec seccomp et Landlock activés (noyau Linux récent, profil de sécurité par défaut de l'environnement de conteneurs). |
| Abhilfe zu `jail` | Restart the backend container and check its log. | Den Backend-Container neu starten und sein Protokoll prüfen. | Den Backend-Container neu starten und sein Protokoll prüfen. | Redémarrez le conteneur du backend et consultez son journal. |

"Hilfsprozesse" steht für die Kindprozesse, in denen Prüfung, Umwandlung und Darstellung laufen.

### Gruppe 6 neu gefasst (freigegeben 2026-12-11, L-02-02)

Diese zwei Zeilen ersetzen die Zeilen `seccomp` und `landlock` der Tabelle oben; sie stehen seit Plan 02-29 so in `php/templates/admin.php` und in allen acht Katalogen. Der erste Satz bleibt wortgleich, nur der zweite Satz wechselt: er nennt die Folge des Fail-closed-Tors (Word und ODT werden nicht analysiert) statt der bisherigen allgemeinen Minderung.

| Zeile (`data-layer`) | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `seccomp` | Network block for helper processes not available (seccomp). Word and ODT files are not analysed; PDF files run with reduced protection. | Netzsperre für Hilfsprozesse nicht verfügbar (seccomp). Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung. | Netzsperre für Hilfsprozesse nicht verfügbar (seccomp). Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung. | Blocage réseau des processus auxiliaires indisponible (seccomp). Les fichiers Word et ODT ne sont pas analysés, les PDF fonctionnent avec une protection réduite. |
| `landlock` | File access restriction for helper processes not available (Landlock). Word and ODT files are not analysed; PDF files run with reduced protection. | Dateizugriffssperre für Hilfsprozesse nicht verfügbar (Landlock). Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung. | Dateizugriffssperre für Hilfsprozesse nicht verfügbar (Landlock). Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung. | Restriction d'accès aux fichiers des processus auxiliaires indisponible (Landlock). Les fichiers Word et ODT ne sont pas analysés, les PDF fonctionnent avec une protection réduite. |

Die Abhilfe-Zeile zu `seccomp`/`landlock` bleibt unverändert: sie nennt weiter, wie der Admin die Schichten einschaltet.

### Gruppe 6 erweitert um die alte Landlock-Fassung (freigegeben 2026-12-13, L-02-03)

Zwei neue Zeilen neben `seccomp`, `landlock` und `jail`, kein Ersatz: sie stehen in einem eigenen Warnbanner (`data-sandbox="scope"`) unter den bestehenden Bannern und erscheinen, sobald Landlock aktiv ist und die gemeldete ABI unter 6 liegt (`degradedLayers` wertet `landlockAbi` aus, Plan 02-27 Task 3). Grundlage ist der Owner-Entscheid vom 11.12.2026 zu Teil C von AR-02-03 ("Hinweis dazu"). **Freigegeben am 2026-12-13** (Wortlaut der Freigabe unten unter "Freigabe", Task 2 von Plan 02-27); gewählt wurden der nominale Satzbau ("Variante B") und die Kernel-Nummer in der Abhilfe ("Nummer ja").

| Zeile (`data-layer`) | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `landlock_scope` | File access restriction for helper processes outdated (Landlock ABI below 6). Analyses run with reduced protection. | Dateizugriffssperre für Hilfsprozesse veraltet (Landlock ABI unter 6). Analysen laufen mit geminderter Schutzwirkung. | Dateizugriffssperre für Hilfsprozesse veraltet (Landlock ABI unter 6). Analysen laufen mit geminderter Schutzwirkung. | Restriction d'accès aux fichiers des processus auxiliaires obsolète (ABI Landlock inférieure à 6). Les analyses fonctionnent avec une protection réduite. |
| Abhilfe zu `landlock_scope` | Run the container on a Linux kernel with Landlock ABI 6 or newer (Linux 6.12 or newer). | Den Container auf einem Linux-Kernel mit Landlock ABI 6 oder neuer betreiben (Linux 6.12 oder neuer). | Den Container auf einem Linux-Kernel mit Landlock ABI 6 oder neuer betreiben (Linux 6.12 oder neuer). | Exécutez le conteneur sur un noyau Linux avec Landlock ABI 6 ou plus récent (Linux 6.12 ou plus récent). |

Hinweise:

- Satzbau wie die bestehenden Zeilen der Gruppe 6: erster Satz nominal, ohne Artikel und ohne Hilfsverb, mit dem Fachwort in Klammern; zweiter Satz die Folge. Der zweite Satz ist wortgleich der am 2026-11-16 freigegebene Satz "Analysen laufen mit geminderter Schutzwirkung." Die Neufassung vom 2026-12-11 ("Word- und ODT-Dateien werden nicht analysiert") passt hier ausdrücklich nicht: bei einer alten Landlock-Fassung sind alle Schichten vorhanden und jede Analyse läuft weiter, nur mit geminderter Wirkung. Das Fail-closed-Tor von L-02-02 greift nur, wenn seccomp oder Landlock ganz fehlt.
- Kein Satz über Signale, und das ist die Kürzung gegenüber der ersten Fassung des Plans: seit Plan 02-27 Task 1 verweigert der seccomp-Filter jedes Profils Signale nach außen (`kill`, `tkill`, `tgkill`, `rt_sigqueueinfo`, `rt_tgsigqueueinfo` außerhalb des Fensters von der eigenen Prozessgruppe bis zur pid-Obergrenze, die pidfd-Aufrufe immer, dazu `prlimit64` für jede pid außer 0 und `fcntl` mit F_SETOWN oder F_SETOWN_EX). Ein Satz "Signale sperrt sie nicht" wäre damit nur halb richtig und würde mehr behaupten, als gilt. Das dauerhafte Tor dafür baut Task 3 in `backend/tests/test_trilingual.py` ein (`test_the_landlock_scope_lines_name_no_signal_behaviour`), es prüft genau diese beiden Katalogschlüssel in allen vier Sprachen auf "signal" und "Signal".
- Was bei ABI unter 6 wirklich gemindert ist: Landlock bindet abstrakte Unix-Sockets und Signale an Prozesse außerhalb der Domäne erst ab ABI 6 (`SCOPE_ABSTRACT_UNIX_SOCKET` und `SCOPE_SIGNAL` in `backend/src/pii_redaction_backend/sandbox/landlock.py`, `handled_access` setzt `scoped` erst ab ABI 6). Die Dateiregeln selbst gelten ab ABI 1, deshalb nennt die Zeile die Dateizugriffssperre als veraltet und nicht als fehlend.
- Beleg der Kernel-Nummer, gelesen am 2026-12-13 auf `man7.org/linux/man-pages/man7/landlock.7.html`, Abschnitt VERSIONS (Tabelle ABI zu Kernel): ABI 1 = 5.13, 2 = 5.19, 3 = 6.2, 4 = 6.7, 5 = 6.10, **6 = 6.12** (neu eingeführt `LANDLOCK_SCOPE_ABSTRACT_UNIX_SOCKET` und `LANDLOCK_SCOPE_SIGNAL`), 7 = 6.15, 8 = 7.0, 9 = 7.1. Unsere Runner melden ABI 8.
- Vorbehalt zur Zahl, aus derselben Quelle und wörtlich: "Users should use the Landlock ABI version rather than the kernel version to determine which features are available. The mainline kernel versions listed here are only included for orientation. Kernels from other sources may contain backported features, and their version numbers may not match." Folge für diesen Plan: geprüft wird im Code allein die ABI (`MIN_SCOPE_ABI = 6` in `ExAppService.php`), nie eine Kernel-Nummer. Die Zahl 6.12 in der Abhilfe ist nur Orientierung für den Admin, weil Distributionen die Funktion zurückportieren können (dann trägt ein älterer Kernel schon ABI 6) und ein neuerer Kernel ohne `CONFIG_SECURITY_LANDLOCK` oder ohne Landlock in `lsm=` trotz hoher Nummer nichts anbietet. Der Owner hat die Zahl am 2026-12-13 ausdrücklich gewollt, abweichend von der Empfehlung des Entwurfs.
- Gemessen am 2026-12-13 mit `backend/tests/out/measure_g6_scope.py` (die sechs Werte stehen von Hand im Messskript, nicht aus einem Katalog und nicht aus dieser Datei gelesen), Befehl, Ausgabe und Gegenprobe in `raw/02-27-texts.log`: Zeile EN 115, DE 117, de_DE 117, FR 153 Zeichen, je zwei Sätze; Abhilfe EN 87, DE 101, de_DE 101, FR 104 Zeichen, je ein Satz. Alle Werte unter 240 Zeichen und unter vier Sätzen, kein Gedankenstrich, kein geschütztes Leerzeichen, kein geschützter Bindestrich, EN nur ASCII, DE und de_DE wortgleich. Die Gegenprobe desselben Skripts erkennt einen Wert, der vier Sätze, 240 Zeichen, einen Gedankenstrich und Nicht-ASCII bricht.
- Französisch ohne Bindestrich zwischen Verb und Pronomen ("Exécutez le conteneur"), die U+2011-Regel vom 29.11.2026 greift hier also nicht; kein `:`, `;`, `?` oder `!` im Satz, also kein geschütztes Leerzeichen nötig. Apostroph wie im übrigen Katalog ASCII.
- Der englische Satz ist der Katalogschlüssel in allen acht Katalogdateien (`php/l10n/{de,de_DE,en,fr}.{json,js}`), die Abhilfe ist ein eigener Schlüssel. Beides trägt Task 3 ein, zusammen mit dem Banner in `php/templates/admin.php` und dem Wort `landlock_scope` in `php/src/admin.ts`.

## Gruppe 7: Ablehnung bei fehlender Schutzschicht (L-02-02)

Freigegeben am 2026-12-11 (Wortlaut unten unter "Freigabe"). Grund `protection_missing`. Die Karte erscheint, wenn eine DOCX- oder ODT-Datei auf einem Host ohne seccomp oder ohne Landlock abgelehnt wird (Owner-Entscheid 11.12.2026 zu AR-02-02, ersetzt D-02-11). Der Text nennt kein Kürzel und keinen Hostzustand (T-02-71); das Fachwort steht nur im Admin-Satz der Gruppe 6.

| Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `protection_missing` T | Word and ODT files cannot be analysed on this server | Word- und ODT-Dateien lassen sich auf diesem Server nicht analysieren | Word- und ODT-Dateien lassen sich auf diesem Server nicht analysieren | Les fichiers Word et ODT ne peuvent pas être analysés sur ce serveur |
| `protection_missing` A | A protection for the conversion is missing. Save the document as PDF and analyse that file, or tell your administrators. | Ein Schutz für die Umwandlung fehlt. Das Dokument als PDF speichern und diese Datei analysieren, oder die Verwaltung informieren. | Ein Schutz für die Umwandlung fehlt. Das Dokument als PDF speichern und diese Datei analysieren, oder die Verwaltung informieren. | Une protection pour la conversion est absente. Enregistrez le document en PDF et analysez ce fichier, ou informez votre administration. |

Hinweise:

- Die neuen französischen Sätze enthalten absichtlich keinen Bindestrich zwischen Verb und Pronomen, damit die U+2011-Regel vom 29.11.2026 hier nicht greift ("Enregistrez le document", nicht "Enregistrez‑le").
- Der Abhilfe-Satz nennt zwei Wege, weil nur einer davon beim Nutzer liegt: die Datei als PDF speichern geht sofort, das Einschalten der Schutzschicht kann nur die Verwaltung.
- Benachrichtigung: der Owner hat am 11.12.2026 `benachrichtigen` entschieden, abweichend vom Vorschlag des Plans und abweichend von D-02-02 (Wortlaut unten unter "Freigabe"). `protection_missing` ist damit kein Fall von `isPrecheckRefusal()`; der Auftrag sendet `job_failed` mit dem bestehenden, bereits freigegebenen Text "An analysis failed" / "The review page shows why.". Ein neuer Benachrichtigungstext entsteht dadurch nicht.

## Gruppe 8: Hinweis Besitzerschutz an der Dateikarte (L-02-07)

Entwurf vom 2026-12-12, **freigegeben am 2026-12-12** (Wortlaut der Freigabe unten unter "Freigabe"). Eine Zeile, Typ Info, Ton wie Gruppe 4 (Makro-Hinweis), aber mit Abhilfe-Satz nach D-02-01. Grundlage ist der Owner-Entscheid vom 11.12.2026 zu AR-02-07 ("Nachbessern: Hinweis an der Karte"): an der Prüfseite soll stehen, dass die Ausgabe die Druck-, Kopier- und Änderungssperren der Quelle nicht übernimmt. Der zweite Satz ist die Abhilfe, weil genau sie die Gefahr hinter T-02-27 abwendet, dass jemand die Kopie ohne die Sperren des Originals herausgibt.

| Ort | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Hinweis (Info) | The copy does not carry the print, copy and change restrictions of the original. Set them again in the copy before handing it out. The original stays unchanged. | Die Kopie übernimmt die Druck-, Kopier- und Änderungssperren des Originals nicht. Diese Sperren vor der Herausgabe in der Kopie neu setzen. Das Original bleibt unverändert. | Die Kopie übernimmt die Druck-, Kopier- und Änderungssperren des Originals nicht. Diese Sperren vor der Herausgabe in der Kopie neu setzen. Das Original bleibt unverändert. | La copie ne reprend pas les restrictions d'impression, de copie et de modification de l'original. Redéfinissez ces restrictions dans la copie avant de la transmettre. L'original reste inchangé. |

Hinweise:

- Wo die Karte steht: Prüfseite des Auftrags, nur im Zustand `review`, als zweite Info-Karte direkt nach dem Makro-Hinweis der Gruppe 4. Sie erscheint nur, wenn der Container im Ack der Review `owner_protection_dropped` gemeldet hat, also nur bei einer PDF, die allein ein Besitzerpasswort trägt. Eine PDF mit Nutzerpasswort wird weiter abgelehnt (Grund `encrypted_pdf`, Gruppe 1).
- Drei Sätze: Lage, Abhilfe, Beruhigung. Die harte Grenze von `backend/tests/test_trilingual.py` ist drei Sätze und 240 Zeichen (`MAX_SENTENCES = 3`, `MAX_CHARACTERS = 240`, Zeilen 152 und 153); der Richtwert von zwei Sätzen aus der Owner-Abnahme wird um einen Satz überschritten. Der Owner hat das am 12.12.2026 ausdrücklich entschieden ("Drei Sätze, so freigeben").
- Gemessen am 2026-12-12 mit `backend/tests/out/measure_g8.py` (Werte von Hand im Messskript, nicht aus dem Katalog gelesen), Befehl und Ausgabe in `raw/02-30-texts.log` Abschnitt 1: EN 160, DE 172, de_DE 172, FR 193 Zeichen, je drei Sätze, kein Gedankenstrich, kein geschütztes Leerzeichen, kein geschützter Bindestrich, EN nur ASCII, DE und de_DE wortgleich. Die Zahlen im Plan (DE 176, EN 158, FR 194) waren geschätzt und sind damit berichtigt.
- Der dritte Satz ist wortgleich der **zweite** Satz des Makro-Hinweises der Gruppe 4, der aus zwei Sätzen besteht ("Macros were removed for the analysis. The original stays unchanged."); Gruppe 3 nutzt dieselbe Zusicherung in eigener Fassung ("Das Original bleibt signiert."). Derselbe Ton, dieselbe Zusicherung.
- Die beiden Info-Karten können **nie zusammen** erscheinen, es gibt also keine doppelte Beruhigung. Belegt am Code: `backend/src/pii_redaction_backend/runner/runner.py:478` verzweigt `if job.expected == "pdf":` und setzt im Zweig für PDF allein `owner_protection_dropped` (Zeile 480); erst der `else`-Zweig für DOCX und ODT setzt `macros_removed` und `external_links_removed` (Zeilen 481 bis 486). `owner_protection_dropped` gibt es damit nur für PDF, `macros_removed` nur für DOCX und ODT.
- Der Protokolleintrag bleibt: `JobService::recordAckFlags` schreibt das Ereignis `owner_protection_dropped` unverändert weiter (`php/lib/Service/JobService.php:343`), die Karte kommt zusätzlich, nicht an seine Stelle (JOB-05).
- Keine Benachrichtigung (D-02-02): der Hinweis steht nur an der Dateikarte. Anders als bei `protection_missing` liegt hier kein Fehler vor, der Auftrag läuft normal bis zur Prüfung durch, und der Nutzer sieht die Prüfseite ohnehin.
- Der Text nennt keinen Dateinamen, keinen Pfad und keinen Wert aus der Datei (T-02-33), nur einen festen Satz. Er nennt auch nicht, dass die Quelle ein Besitzerpasswort trug: das bleibt im Protokoll.
- Französisch ohne Bindestrich zwischen Verb und Pronomen ("avant de la transmettre"), damit die U+2011-Regel vom 29.11.2026 hier nicht greift; kein `:`, `;`, `?` oder `!` im Satz, also kein geschütztes Leerzeichen nötig.
- Deutsch unpersönlich im Infinitiv ("neu setzen"), Französisch mit Imperativ ("Redéfinissez"), wie in den Regeln oben.

## Gruppe 9: Schutzschicht nicht ladbar (L-02-09)

Entwurf vom 2026-12-12, **freigegeben am 2026-12-12** (Wortlaut der Freigabe unten unter "Freigabe", Task 2 von Plan 02-31). Grund `protection_broken`. Die Karte erscheint, wenn eine angebotene Schutzschicht im Kindprozess nicht geladen werden kann (Kind-Exit 71): dann scheitert jede Analyse, bis der Backend-Container neu startet. Grundlage ist der Owner-Entscheid vom 11.12.2026 zu AR-02-09 ("eigener Nutzertext"); bisher sah der Nutzer in diesem Fall `render_failed` ("Die Datei konnte nicht dargestellt werden"), obwohl die Datei in Ordnung ist. Ton wie Gruppe 1: Titel zur Lage, Abhilfe-Satz nach D-02-01.

| Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `protection_broken` T | The analysis is not possible right now | Die Analyse ist gerade nicht möglich | Die Analyse ist gerade nicht möglich | L'analyse n'est pas possible pour le moment |
| `protection_broken` A | A protection for the analysis could not be started. Tell your administrators and analyse the file again afterwards. | Ein Schutz für die Analyse ließ sich nicht starten. Die Verwaltung informieren und die Datei danach neu analysieren. | Ein Schutz für die Analyse ließ sich nicht starten. Die Verwaltung informieren und die Datei danach neu analysieren. | Une protection de l'analyse n'a pas pu démarrer. Informez votre administration, puis relancez l'analyse. |

Freigabe: Owner am 2026-12-12, Antwort "Freigeben (Empfohlen)" über den Checkpoint der Hauptsitzung (Task 2 von Plan 02-31), Wortlaut unverändert wie vorgelegt.

Hinweise:

- Abgrenzung zu Gruppe 7: dort fehlt eine Schicht ganz (`protection_missing`, nur DOCX und ODT, Tor vor dem Download). Hier ist die Schicht angeboten, aber nicht ladbar; das trifft jeden Weg und bleibt fail closed für alle Formate.
- Der Text nennt weder die Schicht noch einen Exit-Code noch den Host (T-02-74). Das Fachwort steht nur im bestehenden Admin-Satz der Gruppe 6 (Zeile `jail` mit ihrer Abhilfe "Den Backend-Container neu starten und sein Protokoll prüfen."); dieser Satz und die Logzeile "jail layer failed" bleiben unverändert.
- Der Nutzer kann hier selbst nichts reparieren, deshalb verweist der Abhilfe-Satz auf die Verwaltung und bietet danach den erneuten Versuch an.
- Benachrichtigung: `protection_broken` ist kein Fall von `isPrecheckRefusal()`, denn es ist ein Fehler des Hosts, kein Urteil über die Datei. Der Auftrag sendet weiter `job_failed` mit dem bestehenden, bereits freigegebenen Text; ein neuer Benachrichtigungstext entsteht nicht.
- Französisch ohne Bindestrich zwischen Verb und Pronomen, damit die U+2011-Regel vom 29.11.2026 nicht greift; kein `:`, `;`, `?` oder `!` im Satz, also kein geschütztes Leerzeichen nötig. Deutsch unpersönlich im Infinitiv ("informieren", "neu analysieren"), Französisch mit Imperativ ("Informez", "relancez").

## Gruppe 10: Grenze für gleichzeitige und gescheiterte Umwandlungen (L-02-11)

Entwurf vom 2026-12-13, **freigegeben am 2026-12-13** (Wortlaut der Freigabe unten unter "Freigabe", Task 2 von Plan 02-32). Grund `too_many_conversions`. Der Satz erscheint als Start-Toast (`refusal()` in startToast.ts) wie `e2e_encrypted` in Gruppe 2, Typ Fehler, bleibt stehen bis zum Schließen. Eine Dateikarte zu diesem Wort entsteht nicht, weil die Ablehnung in `JobService::start()` vor dem Anlegen eines Auftrags fällt; aus demselben Grund steht das Wort nicht in `isPrecheckRefusal()` und es entsteht keine Benachrichtigung (das Wort erreicht `toFailed` nie).

| Grund | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `too_many_conversions` | Several of your documents are still waiting for the analysis or did not finish in time. Wait until they are done, or save the document as PDF and analyse that file. | Mehrere eigene Dokumente warten noch auf die Analyse oder sind an der Zeitgrenze gescheitert. Abwarten, bis sie fertig sind, oder das Dokument als PDF speichern und diese Datei analysieren. | Mehrere eigene Dokumente warten noch auf die Analyse oder sind an der Zeitgrenze gescheitert. Abwarten, bis sie fertig sind, oder das Dokument als PDF speichern und diese Datei analysieren. | Plusieurs de vos documents attendent encore l'analyse ou n'ont pas abouti dans le temps imparti. Attendez la fin du traitement, ou enregistrez le document en PDF et analysez ce fichier. |

Begründung von Zählweise, Schwelle und Fenster, aus der Messung (Lauf 46177278034, Commit 1dee877: exit 137 nach 125,2 CPU-s, SOFFICE-GATE-RUN nach rund 120 000 ms; ohne Jail über 900 CPU-s, mehr Zeit hilft also nicht):

- Gezählt wird BEIDES, als eine Summe: (a) die offenen Analyse-Aufträge des Startenden (status queued oder analyzing) und (b) seine Aufträge mit status failed und reason render_timeout, deren updated_at im Fenster liegt. Grund: eine Zählung nur über beendete Aufträge greift beim Stapelstart nicht, weil der Nutzer fünf DOCX einstellen kann, bevor die erste nach rund 120 s ausläuft; die Warteschlange ist global und arbeitet einen Auftrag zur Zeit, ein solcher Stapel sperrt also alle anderen Nutzer für Minuten.
- MAX_OWN_LOAD = 3: drei mal rund 120 s sind sechs von sechzig Minuten, also höchstens ein Zehntel der Arbeitszeit des einzigen Arbeitsprozesses je Nutzer und Stunde, ob diese Zeit schon verbraucht ist (a) oder gerade beansprucht wird (b). Drei lässt zwei ehrliche Wiederholungen oder zwei wartende Dokumente zu, bevor die Grenze greift.
- TIMEOUT_WINDOW_SECONDS = 3600: eine Stunde, weil die Sperre damit von selbst endet, ohne Admin-Eingriff und ohne Zustandstabelle. Die offenen Aufträge zählen ohne Alter, weil sie jetzt Arbeit beanspruchen.
- Offene Aufträge werden ohne Formatfilter gezählt: das Format steht nicht in pii_jobs (der Container bekommt es beim Claim aus der Datei), und ein Lookup je offener Zeile wäre teuer und verstößt gegen die Regel, dass der Knoten-Lookup nur in FileAccess liegt (test_php_gates Regel 4). Der Text nennt deshalb beide Lagen; deswegen heißt das Wort too_many_conversions und nicht too_many_timeouts.
- Die Grenze greift nur beim START auf DOCX oder ODT: render_timeout kann nur im soffice-Schritt entstehen, ein PDF-Start kann das Problem nicht auslösen und wird nicht bestraft (gleiche Linie wie der PDF-Weg in 02-29). Andere Nutzer bleiben unberührt, beide Abfragen filtern auf den Startenden.
- Schwelle und Fenster sind feste, begründete Konstanten mit Test (D-02-07), kein Admin-Schalter.
- Restwirkung, die bleibt: bis zu drei solcher Dateien je Nutzer und Stunde, also bis zu sechs Minuten Belegung des einzigen Arbeitsprozesses. Steht im Threat-Modell als accept (T-02-80) und liegt dem Owner in Task 2 als eigener Punkt vor.

Hinweise:

- Zwei Sätze je Sprache: Lage (beide Fälle ehrlich benannt, wartend oder an der Zeitgrenze gescheitert) und Abhilfe mit zwei Wegen (abwarten oder als PDF speichern). Ein Text nur über gescheiterte Umwandlungen wäre beim Stapelstart unwahr, weil die Summe auch wartende Aufträge zählt.
- Gemessen am 2026-12-13 mit `backend/tests/out/measure_g10.py` (Werte von Hand im Messskript, nicht aus dem Katalog gelesen), Befehl, Ausgabe und Gegenprobe in `raw/02-32-texts.log`: EN 164, DE 189, de_DE 189, FR 185 Zeichen, je zwei Sätze, alle unter 240, kein Gedankenstrich, kein geschütztes Leerzeichen, kein geschützter Bindestrich, EN nur ASCII, DE und de_DE wortgleich. Die Zahlen im Plan (DE 188, EN 162, FR 183) waren geschätzt und sind damit berichtigt.
- Deutsch unpersönlich im Infinitiv ("Abwarten", "speichern", "analysieren"), Französisch mit "vous" im Imperativ ("Attendez", "enregistrez", "analysez"), wie in den Regeln oben.
- Französisch ohne Bindestrich zwischen Verb und Pronomen ("enregistrez le document", "analysez ce fichier"), die U+2011-Regel vom 29.11.2026 greift hier also nicht; kein `:`, `;`, `?` oder `!` im Satz, also kein geschütztes Leerzeichen nötig. Apostroph wie im übrigen Katalog ASCII.

Freigabe: Owner am 2026-12-13, über den Checkpoint der Hauptsitzung (Task 2 von Plan 02-32). Gewählt wörtlich: **"summe-drei (Empfohlen)"** für die Zählweise und **"Freigeben (Empfohlen)"** für Text und Restwirkung. Damit freigegeben: die Summenzählung (offene Analyse-Aufträge mit status queued oder analyzing plus render_timeout-beendete Aufträge der letzten 3600 s, als eine Summe), Schwelle MAX_OWN_LOAD = 3, Fenster TIMEOUT_WINDOW_SECONDS = 3600, nur für Starts auf DOCX und ODT; der Wortlaut der Toast-Zeile bleibt in allen drei Sprachen unverändert wie entworfen. Die Restwirkung von bis zu sechs Minuten Belegung des einzigen Arbeitsprozesses je Nutzer und Stunde ist am 2026-12-13 akzeptiert und bleibt als accept T-02-80 im Threat-Modell.

## Freigabe

Freigabe: erteilt am 2026-11-16

Der Owner hat alle Texte wie entworfen freigegeben. Antworten auf die sechs Rückfragen:

1. `de_DE` bleibt unpersönlich im Infinitiv wie in Phase 1, keine Sie-Form; Spalte de_DE bleibt gleich DE.
2. Der Abhilfe-Rat zu `e2e_encrypted` bleibt auf der Dateikarte; der Start-Toast bleibt ohne Rat.
3. Die Seitengrenze steht in Ziffern: "300".
4. "neu analysieren" bleibt (statt "erneut starten").
5. "Hilfsprozesse" bleibt als Wort für die Kindprozesse im Admin-Hinweis.
6. "Das Original bleibt signiert." bleibt im Kartentext der Signatur-Bestätigung.

Hinweis für Plan 02-18: Eine abgebrochene Analyse mit Grund `signature_declined` (Status `cancelled`) darf nicht den allgemeinen Abbruch-Text "Die Datei wurde gelöscht" zeigen, sondern die Texte aus Gruppe 1 (`signature_declined` T/A).

### Freigabe der Gruppe 7 und der neuen Gruppe-6-Zeilen: erteilt am 2026-12-11

Vorlage: Task 2 von Plan 02-29 (drei Fragen). Antwort des Owners vom 11.12.2026, im Wortlaut; nur
die Umlaute sind normalisiert (der Owner schrieb sie als ae/oe/ue, der Wortlaut ist unverändert):

1. **Texte: FREIGEGEBEN.** Der Wortlaut in `02-TEXTS.md` bleibt unverändert wie entworfen, in
   allen drei Sprachen, Gruppe 7 (Dateikarte) und die zwei geänderten Admin-Sätze zu seccomp und
   landlock in Gruppe 6. Keine Nachtextung.
2. **PDF-Weg: `pdf-offen`.** Fehlt seccomp oder Landlock (oder ist der Schutzzustand unbekannt),
   wird ein DOCX- oder ODT-Auftrag abgelehnt, bevor die Datei in den Container geladen wird. Ein
   PDF-Auftrag läuft auf demselben Aufbau weiter. Die Torbedingung im Runner greift also nur für
   `docx` und `odt`. Der Admin-Satz bleibt deshalb wie freigegeben ("PDF-Dateien laufen mit
   geminderter Schutzwirkung"). Begründung für den Code-Kommentar: der PDF-Weg startet
   LibreOffice nie (`runner.py:432` verzweigt `if job.expected == "pdf":`, nur der `else`-Zweig
   ruft `_sanitize` und `_soffice`), und die verbleibende Restwirkung (precheck-Kind und
   render-Kind lesen die Datei weiter ohne Netzsperre) ist die bewusst akzeptierte Restwirkung
   AR-02-02 / T-02-72.
3. **Benachrichtigung: `benachrichtigen`.** `protection_missing` benachrichtigt den Nutzer,
   abweichend vom Vorschlag des Plans und abweichend von D-02-02. Begründung, die so in
   `02-TEXTS.md` und in den Code-Kommentar gehört: D-02-02 schweigt, weil der Nutzer die Ursache
   selbst beheben kann; hier liegt die Ursache am Host und nur die Verwaltung kann sie beheben,
   deshalb darf der Auftrag nicht stumm liegen bleiben. Der Fall entsteht nur auf einem falsch
   aufgesetzten Host, nicht im Normalbetrieb. Plan 02-31 entscheidet den verwandten Fall
   `protection_broken` ebenso.

Was das für den Text heißt: kein Wort der vier Zeilen hat sich geändert. Die Benachrichtigung
braucht keinen neuen Text, weil `job_failed` seinen am 2026-11-16 freigegebenen Text behält
("An analysis failed" / "The review page shows why."); der Grund steht an der Dateikarte.

### Freigabe der Gruppe 8: erteilt am 2026-12-12

Vorlage: Task 2 von Plan 02-30 (zwei Fragen, Wortlaut und Satzzahl). Antwort des Owners vom
12.12.2026, im Wortlaut:

1. **Gewählte Option, wörtlich: "Drei Sätze, so freigeben".** Keine Änderung am Wortlaut in einer
   der drei Sprachen.
2. **Der dritte Satz bleibt drin.** Der Owner hat die Frage nach dem dritten Satz ausdrücklich
   entschieden: "Das Original bleibt unverändert." / "The original stays unchanged." /
   "L'original reste inchangé." bleibt stehen.

Entscheidungsgrundlage, die dem Owner vorlag und die hier mitgeschrieben wird: die Zeile liegt
innerhalb der harten Schranke von drei Sätzen und 240 Zeichen; der dritte Satz ist wortgleich ein
am 16.11.2026 freigegebener Satz aus dem Makro-Hinweis der Gruppe 4; und die beiden Karten können
nie zusammen erscheinen, es gibt also keine Wiederholung (Beleg am Code in den Hinweisen der
Gruppe 8, `runner.py:478-486`).

Damit gilt für Gruppe 8 dasselbe wie für Gruppe 7: kein Wort hat sich zwischen Entwurf und
Freigabe geändert. Der englische Satz ist der Katalogschlüssel in allen acht Katalogdateien.

### Freigabe der Gruppe 9: erteilt am 2026-12-12

Vorlage: Task 2 von Plan 02-31 (eine Frage, Wortlaut der Titel- und Abhilfe-Zeile in EN, DE, de_DE
und FR). Antwort des Owners vom 12.12.2026 über den Checkpoint der Hauptsitzung, im Wortlaut:
**"Freigeben (Empfohlen)"**. Keine Änderung am Wortlaut in einer der drei Sprachen.

Entscheidungsgrundlage, die dem Owner vorlag: der Text erscheint, wenn jede Analyse scheitert, bis
der Backend-Container neu startet; der Admin-Hinweis der Gruppe 6 (Zeile `jail`) und die Logzeile
"jail layer failed" bleiben unverändert; der Text nennt absichtlich keine Schicht und keinen Code
(T-02-74).

Damit gilt für Gruppe 9 dasselbe wie für Gruppe 7 und 8: kein Wort hat sich zwischen Entwurf und
Freigabe geändert. Der englische Satz ist der Katalogschlüssel in allen acht Katalogdateien.

### Freigabe der Gruppe 10: erteilt am 2026-12-13

Vorlage: Task 2 von Plan 02-32 (Toast-Zeile in drei Sprachen, Zählweise, Schwelle, Fenster und
Restwirkung in einer Nachricht). Antwort des Owners vom 13.12.2026 über den Checkpoint der
Hauptsitzung, im Wortlaut der gewählten Optionen:

1. **Zählweise: "summe-drei (Empfohlen)".** Die Grenze bleibt bei drei, als Summe aus den
   offenen Analyse-Aufträgen des Startenden (status queued oder analyzing) und seinen mit
   render_timeout beendeten Aufträgen der letzten 3600 s, nur für Starts auf DOCX und ODT.
   PDF-Starts und andere Nutzer bleiben unberührt, die Sperre endet nach einer Stunde von
   selbst.
2. **Text und Restwirkung: "Freigeben (Empfohlen)".** Der Toast-Text bleibt in EN, DE, de_DE
   und FR wortgleich wie entworfen. Die Restwirkung (bis zu drei solcher Dateien je Nutzer und
   Stunde, also bis zu sechs Minuten Belegung des einzigen Arbeitsprozesses) ist akzeptiert und
   steht als accept T-02-80 im Threat-Modell von Plan 02-32.

Damit gilt für Gruppe 10 dasselbe wie für die Gruppen 7 bis 9: kein Wort hat sich zwischen
Entwurf und Freigabe geändert. Der englische Satz ist der Katalogschlüssel in allen acht
Katalogdateien; die Konstanten MAX_OWN_LOAD = 3 und TIMEOUT_WINDOW_SECONDS = 3600 gehen so in
Task 3.

### Freigabe der neuen Gruppe-6-Zeilen zu `landlock_scope`: erteilt am 2026-12-13

Vorlage: Task 2 von Plan 02-27 (zwei Fragen in einer Nachricht, dazu zwei vollständige Varianten
in vier Spalten, die gemessenen Zeichen- und Satzzahlen und der Beleg der Kernel-Fassung).
Antwort des Owners vom 13.12.2026 über den Checkpoint der Hauptsitzung, im Wortlaut der
gewählten Optionen: **"freigegeben, Variante B, Nummer ja"**.

1. **Satzbau: "Variante B".** Der nominale Bau der bestehenden Gruppe 6 gewinnt gegen den
   Entwurf des Plans ("Die Dateizugriffssperre ... ist veraltet"). Freigegeben ist damit
   "Dateizugriffssperre für Hilfsprozesse veraltet (Landlock ABI unter 6). Analysen laufen mit
   geminderter Schutzwirkung." in DE und de_DE, "File access restriction for helper processes outdated (Landlock ABI below 6). Analyses run with reduced protection." als Quelltext und
   "Restriction d'accès aux fichiers des processus auxiliaires obsolète (ABI Landlock inférieure à 6). Les analyses fonctionnent avec une protection réduite." im Französischen.
2. **Kernel-Nummer: "ja".** Die Abhilfe nennt die Nummer: "Den Container auf einem Linux-Kernel mit Landlock ABI 6 oder neuer betreiben (Linux 6.12 oder neuer)." (DE und de_DE),
   "Run the container on a Linux kernel with Landlock ABI 6 or newer (Linux 6.12 or newer)." (EN), "Exécutez le conteneur sur un noyau Linux avec Landlock ABI 6 ou plus récent (Linux 6.12 ou plus récent)." (FR). Das ist eine Entscheidung gegen die Empfehlung des
   Entwurfs, die "ohne Nummer" vorschlug. Begründungssatz, der auf Wunsch des Owners
   mitgeschrieben wird: die Kernel-Doku selbst nennt ihre Tabelle nur Orientierung
   ("The mainline kernel versions listed here are only included for orientation. Kernels from
   other sources may contain backported features, and their version numbers may not match.",
   man7.org `landlock.7`, Abschnitt VERSIONS, gelesen am 2026-12-13), weil Distributionen die
   Funktion zurückportieren; das harte Kriterium bleibt deshalb die Landlock-ABI, und die
   Prüfung im Code steht allein auf ihr (`MIN_SCOPE_ABI = 6`), nicht auf der Zahl 6.12.

Was das für den Text heißt: gegenüber dem Entwurf hat sich der Satzbau der Zeile geändert
(nominal statt mit Artikel und Hilfsverb) und die Abhilfe hat die Nummer in Klammern bekommen.
Der zweite Satz der Zeile und die Aussage der Abhilfe sind unverändert. Die Werte oben in
Gruppe 6 sind der freigegebene Stand; Task 3 trägt genau sie in die acht Kataloge, das Banner
und die PHPUnit-Fälle ein.
