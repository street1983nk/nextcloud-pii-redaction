# Roadmap: PII Redaction

## Overview

Zuerst werden die Grundlagen gelegt, die sich später nicht mehr billig ändern lassen: zwei Apps (PHP-App `pii_redaction` und ExApp `pii_redaction_backend`) beweisen im Lockstep auf NC 33 bis 35 den ganzen Weg von der Dateiaktion bis zur Dummy-Kopie, mit einem Datenmodell ohne Klartext in Nextcloud, Etag-Bindung und Logging-Allowlist. Danach kommt Sicherheit vor Funktion: Kindprozess-Sandbox und gehärteter Dateieingang vor jedem Format, ein einziger Positionsindex vor allem, was markiert oder entfernt, und ein mit fremden Werkzeugen erzeugter Leck-Zoo samt unabhängigem Leck-Prüfer, bevor echte Schwärzung als erledigt gilt. Auf diesem Fundament entstehen Schwärzung für Text-PDF, DOCX/ODT mit Ausgabe-PDF, die Erkennung, die Prüfseite, Freigabe und Ablage, Rechtsgrundlagen und Protokoll (damit steht der Kernwert), dann Scans, Pseudonymisierung, EN/FR auf DE-Niveau und zum Schluss die Release-Härtung mit Volltest.

Projektmodus: standard, Owner-Entscheid "Schichten mit Sicherheit zuerst". 15 Phasen bei Granularität standard; begründet durch den Umfang (79 Anforderungen, zwei Apps, drei Formate plus Scans, zwei Ausgabemodi) und durch harte Reihenfolge-Regeln aus der Recherche (Sandbox vor Formaten, Index vor Markieren, Prüfer vor Schwärzung). Gegenüber dem 14-Phasen-Vorschlag der Recherche ist "Workflow, Ablage, Rechtsgrundlagen, Protokoll" in zwei Phasen geteilt (Freigabe und Ablage, dann Rechtsgrundlagen und Protokoll), weil beide eigenständig prüfbar sind und zusammen 13 Anforderungen tragen würden. Testsatz und `logic/` laufen ab Phase 1 begleitend.

## v1.0 Erstes Release (Phasen 1 bis 15)

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Zwei-App-Gerüst und Integrationsbeweis** - PHP-App und ExApp im Lockstep, Dateiaktion bis Dummy-Kopie, Auftrag an Datei-ID und Etag, kein Klartext in Nextcloud, Warteschlange
- [x] **Phase 2: Sicherer Dateieingang und Kindprozess-Sandbox** - Parser nur in Kindprozessen ohne Geheimnis, Vorprüfung, Bomben-/XXE-Korpus, Ablehnung mit Grund, versteckte Netzaufrufe abgestellt (komplett 16.12.2026: 41/41 Pläne, SECURITY 103/103, VERIFICATION passed)
- [x] **Phase 3: Positionsindex und Dokumentmodell** - Ein Index für Anzeige, Suche, Erkennung und Schwärzung, Normalisierung mit Rückabbildung, unsichtbare Inhalte, OCR für Bilder in Text-PDFs (komplett 18.12.2026: 18/18 Pläne, SECURITY 46/48 bestätigt und die zwei offenen geschlossen, VERIFICATION 4/4 Erfolgskriterien, UI-Abnahme durch den Owner; die Stelle einer DOCX/ODT-Spanne im Vorschau-PDF bleibt laut AR-03-06 Phase 7)
- [x] **Phase 4: Testsatz, Leck-Zoo und Eval-Harness** - Leckklassen-Korpus mit Kanarienwerten aus fremden Werkzeugen, Leckrate als Hauptkennzahl, Holdout von anderer Hand
- [ ] **Phase 5: Unabhängiger Leck-Prüfer** - Eigenes Paket ohne PyMuPDF und ohne gemeinsamen Code, sieben Prüfschichten (in der Meldung "Text", "Dateidaten", "Bild"), fail-closed
- [ ] **Phase 6: Echte Schwärzung Text-PDF** - Entfernen unter jeder Fläche, Allowlist-Bereinigung, Neuschreiben, gerundete Balken, Modus "Höchste Sicherheit"
- [ ] **Phase 7: Echte Schwärzung DOCX/ODT und Ausgabe-PDF** - ZIP-Allowlist über alle Teile, Diagramme/SmartArt/OLE entfernt, getaggtes PDF über LibreOffice, E2E-Lecktest in CI
- [ ] **Phase 8: Erkennung** - Gründlicher Stapel als Standard, deutsche Prüfziffer-Erkenner, drei Stufen, Entitäten, Amtsträger, Modelle mit sha256, RAM-Wächter
- [ ] **Phase 9: Prüfseite** - Seitenübersicht, Kästchen, Entitätenliste, Annehmen/Ablehnen, Suchen und schwärzen, Flächen, Tastaturfluss, BITV
- [ ] **Phase 10: Freigabe und Ablage** - Status, Vier-Augen, Kopie neben dem Original nach bestandener Nachprüfung, Lebensdauer und Löschung des Prüfzustands, Netzfreiheit belegt
- [ ] **Phase 11: Rechtsgrundlagen und Protokoll** - Label-Sätze je Schwärzung, Länder-Sätze "ungeprüft", Protokoll PDF + JSON ohne Klartext, Begründungsliste
- [ ] **Phase 12: Scans und OCR** - Eigene OCR als einzige Koordinatenquelle, OCR-Qualität je Seite, Pixelschwärzung und frische Textebene
- [ ] **Phase 13: Pseudonymisierung** - Gleichwertiger Modus, konsistente Pseudonyme ohne echte Initialen, Flexion DE/EN/FR, Positivprüfung
- [ ] **Phase 14: EN/FR auf DE-Niveau** - Eigene Regeln und Modelle für EN und FR, Leckrate je Sprache als Gate
- [ ] **Phase 15: Release-Härtung und Volltest** - Admin-Zustände, Dreisprachigkeit, Messung amd64/arm64, Sicherheitsaudit, Playwright-Abnahme und Volltest DE/EN/FR

## Phase Details

### Phase 1: Zwei-App-Gerüst und Integrationsbeweis

**Goal**: Der Admin installiert beide Apps, und ein berechtigter Nutzer startet aus der Dateien-App einen Auftrag, der als Hintergrundarbeit läuft, eine Platzhalter-Seite über die PHP-App zeigt und eine Benachrichtigung schickt; Datenmodell, Etag-Bindung, Warteschlange und Logging-Regeln stehen, bevor irgendeine Phase Klartext speichert.
**Depends on**: Nothing (first phase)
**Requirements**: PLAT-01, PLAT-02, PLAT-03, PLAT-05, JOB-01, JOB-02, JOB-03, JOB-04, JOB-06
**Success Criteria** (what must be TRUE):

  1. Admin installiert `pii_redaction` (PHP) und `pii_redaction_backend` (ExApp) auf NC 33, 34 und 35 (amd64 und arm64, HaRP); CI belegt Lockstep-Version und ein Upgrade beider Apps; fehlt die Gegen-App, ist sie nicht erreichbar oder hat sie eine andere Version, sieht der Admin eine klare Meldung.
  2. Ein Nutzer wählt bei einer PDF-, DOCX- oder ODT-Datei "Schwärzen / Pseudonymisieren", sieht ehrlichen Fortschritt und Warteschlangenposition, bekommt eine Benachrichtigung ohne Fundinhalt und öffnet eine Platzhalter-Prüfseite mit Seite 1 als Bild, ausgeliefert über die PHP-App mit Rechte-Recheck bei jeder Anfrage; eine Dummy-Kopie entsteht per `newFile()` als Auftraggeber neben dem Original.
  3. Ein Nutzer ohne Leserecht (auch über Gruppenordner-ACL oder entzogene Freigabe) kann weder starten noch die Seite öffnen; eine Freigabe mit Download-Sperre blockiert den Start; der Container hat keine Browser-Routen (Test).
  4. Ändert sich das Original nach dem Start, wird der Auftrag als ungültig gemeldet (Etag-Wechsel im Test).
  5. Es läuft höchstens ein Auftrag zur Zeit je Container; Nextcloud-Tabellen und Logs enthalten nur geschlossene Status- und Grundlisten, ein Kanarienwert aus dem Dummy-Dokument taucht weder in der DB noch in Logs auf.

**Plans**: 21 plans in 10 Wellen

Plans:

- [x] 01-01-PLAN.md: Gerüst: backend/ und php/, Paketfreigabe, Lockstep-Gate, php.yml (Welle 1)
- [x] 01-02-PLAN.md: Datenmodell: Migration ohne Klartext, Enums, JobMapper mit Sperrzeile und Lease (Welle 2)
- [x] 01-03-PLAN.md: Kataloge DE/de_DE/EN/FR, PHP-Gates, Log-AST-Gate, Dreisprachigkeits-Test mit U+00A0 (Welle 2)
- [x] 01-04-PLAN.md: FileAccess-Recheck mit Download-Sperre, ReaderContext, ExAppService, Handshake (Welle 2)
- [x] 01-05-PLAN.md: Kindprozesse ohne Geheimnis, Magic-Bytes, Rendering, LibreOffice, Platzhalter-PDF, Image (Welle 2)
- [x] 01-06-PLAN.md: Container-Kern: Logs ohne Inhalt, Enums, nc.py, Companion, RAM-Wächter (Welle 3)
- [x] 01-07-PLAN.md: Früher Push auf phase-01 mit Owner-Freigabe, php.yml und python.yml grün (Welle 4)
- [x] 01-08-PLAN.md: JobService, NotificationSender, JobController: Start und Status mit Recheck und Etag (Welle 5)
- [x] 01-09-PLAN.md: Dateiaktion, Prüfseite (Vue), Admin-Skript, Vite-Build (Welle 5)
- [x] 01-10-PLAN.md: Runner mit Semaphore und Zulassung, signierte Container-Endpunkte, main.py (Welle 5)
- [x] 01-11-PLAN.md: Admin-Statusbereich mit sieben Zuständen und Apps-Link (Welle 5)
- [x] 01-12-PLAN.md: QueueController und auftragsgebundenes Gateway (Welle 6)
- [x] 01-13-PLAN.md: ReviewController: Prüfseite, Seitenbild-Proxy, Platzhalter-Aktion (Welle 6)
- [x] 01-14-PLAN.md: Notifier, Suffix, PublishService/PublishJob, Listener, Application (Welle 6)
- [x] 01-21-PLAN.md: Zweiter früher Push auf phase-01 mit Owner-Freigabe, phpunit der Wellen 5 und 6 grün (Welle 7)
- [x] 01-15-PLAN.md: deploy-harp.yml mit sieben Beinen, Saat, Fixtures, Kernweg (Welle 8)
- [x] 01-16-PLAN.md: Playwright-Suite nach UI-SPEC-Prüfvertrag (Welle 8)
- [x] 01-17-PLAN.md: CI-Prüfskripte Rechte, Etag, Warteschlange, Routen, Kanarie, Messung (Welle 8)
- [x] 01-18-PLAN.md: Upgrade-Job, Drift-Schritte, zwei Store-Archive (Welle 9)
- [x] 01-19-PLAN.md: Doku DE/EN/FR, DESIGN, PRODUCT, CHANGELOG, Umlaut-Audit (Welle 9)
- [x] 01-20-PLAN.md: Owner: Push, CI, Messwerte, Zertifikatsstatus, gemeinsame Playwright-Abnahme (Welle 10)

**UI hint**: yes
**Research flag**: Standardmuster (AVS-Zwei-App-Muster, Gateway, Queue mit Lease, ExAppService). Zu klären: Dateiaktion über `@nextcloud/files` 4.x mit Vite-Build auf NC 33 bis 35, Streaming über HaRP, Zertifikat `pii_redaction_backend` (#1419). Container-Messwerte (RSS, Kaltstart) hier oder in Phase 2 erheben, RAM-Schwellen erst danach festschreiben.

### Phase 2: Sicherer Dateieingang und Kindprozess-Sandbox

**Goal**: Keine bösartige oder kaputte Datei kann die ExApp übernehmen oder ins Netz rufen: alle Parser laufen isoliert und begrenzt, gefährliche Eingaben werden vor dem Parsen mit konkretem Grund abgewiesen.
**Depends on**: Phase 1
**Requirements**: SAFE-01, SAFE-02, SAFE-03, SAFE-04, JOB-05, RES-02
**Success Criteria** (what must be TRUE):

  1. Ein Test belegt, dass jeder Parser-Kindprozess (PDF, ZIP, XML, LibreOffice, OCR) kein AppAPI-Geheimnis in der Umgebung sieht, Zeit- und Speichergrenzen hat und bei Überschreitung mit der ganzen Prozessgruppe beendet wird (keine LibreOffice-Zombies).
  2. Der Bomben-, XXE-, Doppelnamen- und External-Rels-Korpus läuft in CI und wird abgewiesen, ohne dass der Container abstürzt oder hängt; ein Test-DOCX mit externem Bild und Makro löst keinen Netzaufruf aus.
  3. Ein Nutzer, der eine verschlüsselte, Ende-zu-Ende-verschlüsselte, defekte, falsch benannte (Magic-Bytes) oder zu große Datei (über 300 Seiten) startet, sieht einen konkreten Ablehnungsgrund; bei einer signierten PDF wird vor der Analyse gemeldet, dass die Signatur wegfällt.
  4. Ein Lauf im Container mit `--network none` zeigt, dass Presidio, tldextract und GLiNER2 keine versteckten Netzaufrufe mehr auslösen.

**Plans**: 25 plans in 8 Wellen

Plans:
**Wave 1**

- [x] 02-01-PLAN.md: Textentwurf DE/de_DE/EN/FR und Owner-Freigabe vor dem Bau (Welle 1)
- [x] 02-02-PLAN.md: Abhängigkeiten pikepdf, lxml, Erkennungsstapel exakt gepinnt, Paket-Freigabe, pytest-Marker (Welle 1)
- [x] 02-03-PLAN.md: Sandbox-Bausteine: Profile, seccomp- und Landlock-Hülle per ctypes (Welle 1)
- [x] 02-04-PLAN.md: Grenzwert-Tabelle, Magic-Bytes, ZIP-Vorprüfung nach Findling-Muster (Welle 1)
- [x] 02-05-PLAN.md: Lockstep-Wörter Reason/Status/AckResult/Stage und Protokoll-Aktionen (Welle 1)
- [x] 02-06-PLAN.md: Dockerfile frpc 0711, Offline-ENV, libseccomp2, Teststufe nie gepusht (Welle 1)
- [x] 02-07-PLAN.md: Korpus-Erzeuger mit Selbsttest und Positivkontrollen, Marker-Hook container/linux, Messwert-Helfer (Welle 1)

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 02-08-PLAN.md: Jail-Startprogramm, Gruppen-Reaper, run_child mit Profil, Spawn-Gate (Welle 2)
- [x] 02-09-PLAN.md: XML- und PDF-Vorprüfung (Welle 2)
- [x] 02-10-PLAN.md: Offline-Schalter Presidio/tldextract/GLiNER2 und Netz-Tripwire (Welle 2)
- [x] 02-11-PLAN.md: PHP: E2E-Ordnerprüfung, Signatur-Bestätigungszustände, Protokollfelder (Welle 2)
- [x] 02-12-PLAN.md: sandbox.yml mit --network none, Host-Mitschnitt, Modell-Cache (Welle 2)

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 02-13-PLAN.md: Bereiniger DOCX/ODT vor LibreOffice (Welle 3)
- [x] 02-14-PLAN.md: Server nicht dumpbar, Subreaper, Fähigkeitsprobe, /status sandbox, jail failed im Betrieb, Smoke-Container-Test (Welle 3)
- [x] 02-15-PLAN.md: Claim/Ack-Vertrag und Routen Bestätigen/Abbrechen (Welle 3)

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 02-16-PLAN.md: Früher Push auf phase-02 mit Owner-Freigabe, Linux/PHP/Image-CI grün (Welle 4)
- [x] 02-17-PLAN.md: Kinder precheck/sanitize und gehärtetes LibreOffice-Profil (Welle 4)
- [x] 02-18-PLAN.md: Dateikarte: Ablehnungsgründe, Signatur-Bestätigung, Makro-Hinweis, Kataloge (Welle 4)

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 02-19-PLAN.md: Runner-Integration: Vorprüfung, confirm, Bereiniger, 300-Seiten-Deckel (Welle 5)
- [x] 02-20-PLAN.md: Admin-Hinweis geminderter Schutz (Welle 5)

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 02-21-PLAN.md: Container-Beweis Geheimnis-Lesewege, Grenzen, Zombies, Korpus (Welle 6)
- [x] 02-22-PLAN.md: Container-Beweis LibreOffice-Netz und RES-02 mit --network none (Welle 6)
- [x] 02-23-PLAN.md: deploy-harp refusals.sh und Playwright-Karten (Welle 6)

**Wave 7** *(blocked on Wave 6 completion)*

- [x] 02-24-PLAN.md: Push, CI-Messungen, RLIMIT_AS LibreOffice, A1 (Welle 7)

**Wave 8** *(blocked on Wave 7 completion)*

- [x] 02-25-PLAN.md: AR-Vorlagen einzeln zum Owner, gemeinsame UI-Abnahme (Welle 8; Task 1 und Task 2 am 11.12.2026 erledigt, 17 ARs entschieden, Task 3 abgelöst durch 02-39, Abnahme 15.12.2026)

**Wave 9** *(Lückenrunde vom 11.12.2026, blocked on Wave 8 start)*

- [x] 02-29-PLAN.md: L-02-02 fail closed ohne seccomp oder Landlock, Grund protection_missing (Welle 9)
- [x] 02-33-PLAN.md: L-02-04 Netz-Stolperdraht im Serverprozess mit Ausnahme nur für Nextcloud (Welle 9)

**Wave 10** *(blocked on Wave 9 completion)*

- [x] 02-30-PLAN.md: L-02-07 Hinweis, dass die Kopie den Besitzerschutz der Quelle nicht übernimmt (Welle 10)
- [x] 02-37-PLAN.md: L-02-15 Kanarienwerte nie im Klartext in die CI-Ausgabe (Welle 10)

**Wave 11** *(blocked on Wave 10 completion)*

- [x] 02-26-PLAN.md: L-02-01 Wächter gegen Gabelflut im Elternprozess, fail closed (Welle 11; abgeschlossen 2026-12-12, Lauf 48994039492)
- [x] 02-31-PLAN.md: L-02-09 eigener Grund protection_broken statt render_failed (Welle 11) -- komplett 13.12., Lauf 49063311005 auf 1822a2b

**Wave 12** *(blocked on Wave 11 completion)*

- [x] 02-32-PLAN.md: L-02-11 Grenze je Nutzer über offene und gescheiterte Umwandlungen (Welle 12) -- komplett 13.12., PHPUnit 49094244242 (360 Tests) auf 94b635f
- [x] 02-34-PLAN.md: L-02-10 SVG- und EMF-Bombe gegen den Speicherdeckel messen (Welle 12)

**Wave 13** *(blocked on Wave 12 completion)*

- [x] 02-27-PLAN.md: L-02-03 Signalsperre nach außen und Admin-Hinweis bei Landlock-ABI unter 6 (Welle 13) -- komplett 13.12., Lauf 49099875903 (Sandbox, amd64 und arm64 grün) und 49099875873 (PHPUnit, 371 Tests) auf 05fe9bf

**Wave 14** *(blocked on Wave 13 completion)*

- [x] 02-35-PLAN.md: L-02-13 Tesseract ins Image, ocr-Profil mit echter Arbeit messen (Welle 14) -- komplett 13.12., Lauf 49149333774 (Sandbox, amd64 und arm64 success) auf 0b39771; Tesseract-Schicht 30216058 Byte (amd64) und 30803818 Byte (arm64)

**Wave 15** *(blocked on Wave 14 completion)*

- [x] 02-28-PLAN.md: L-02-12 Speicherflut im detect-Kind messen, Außenblick auf den Messcontainer (Welle 15)
- [x] 02-39-PLAN.md: L-02-18 fehlende Playwright-Bilder, danach die gemeinsame UI-Abnahme (Welle 15; Lauf 49537749693 grün, Owner-Abnahme 15.12.2026)

**Wave 16** *(blocked on Wave 15 completion)*

- [x] 02-36-PLAN.md: L-02-14 docker.yml-Lauf mit SOFFICE-GATE am gepushten Digest belegen (Welle 16) -- komplett 15.12., Lauf 49567409866 (workflow_dispatch auf phase-02, e48e92f, amd64 und arm64 success, merge skipped, kein Cache-Export); LibreOffice 4:26.8.3.1-0+deb13u1
- [x] 02-41-PLAN.md: oom_score_adj=1000 für jedes Jail-Kind und torlose Leiterstufe 1,0 x VmPeak (Welle 16) -- komplett 15.12., Lauf 49505624309 (Sandbox, amd64 und arm64 success) auf 49a727f; Opfertabelle child=1 other=0, Messprozess 999

**Wave 17** *(blocked on Wave 16 completion)*

- [x] 02-38-PLAN.md: L-02-17 Mehrkern-OOM-Ecke nachstellen, Ersatz als Ersatz gekennzeichnet (Welle 17)

**Wave 18** *(blocked on Wave 17 completion)*

- [x] 02-40-PLAN.md: L-02-19 maskierter Familienvergleich und Sperre der Senderufe, vorbestehende Filterlücke (Welle 18)

**Research flag**: Netz-Namespace/Prozessisolation unter HaRP/Docker (bubblewrap meist durch seccomp gesperrt, sonst Restrisiko dokumentieren), LibreOffice-25.2-Härtungsschlüssel (Makros, externe Links) mit Netzwerkmitschnitt.

### Phase 3: Positionsindex und Dokumentmodell

**Goal**: Jedes Dokument hat genau einen Positionsindex, auf dem Anzeige, Suche, Erkennung und Schwärzung arbeiten, so dass die Oberfläche nie etwas anderes markiert, als die Schwärzung entfernt; verborgene Inhalte werden sichtbar gemacht statt übersehen.
**Depends on**: Phase 2
**Requirements**: DOC-01, DOC-02, DOC-03, DOC-04
**Success Criteria** (what must be TRUE):

  1. Für Text-PDF liefert der Index Zeichen-Boxen, für DOCX/ODT einen Textstrom mit Quellanker über alle Teile (Kopf/Fuß, Fußnoten, Kommentare, Textfelder); ein Rundweg-Test bildet jede Textspanne auf dieselbe Stelle in Seitenbild bzw. Vorschau-PDF ab.
  2. Text mit Ligaturen, weichen Trennstrichen, geschützten Leerzeichen und Nullbreite-Zeichen wird normalisiert gefunden und exakt auf die Originalpositionen zurückgeführt (Testkorpus).
  3. Unsichtbarer oder weißer Text, ausgeschaltete Ebenen, Text außerhalb des Seitenbereichs, verborgener Text, nicht angezeigte Kopf- und Fußzeilen und Metadaten erscheinen als Hinweise im Dokumentmodell.
  4. Personenbezogener Text in einem eingebetteten Bild einer Text-PDF wird per OCR in den Index aufgenommen und ist für die Erkennung sichtbar.

**Plans**: 18 plans in 10 Wellen

Plans:
- [x] 03-01-PLAN.md: Testdateien je Fallklasse ohne PyMuPDF (PDF, DOCX, ODT, OCR-Bild)
- [x] 03-02-PLAN.md: Index-Verträge und Normalisierung mit Rückabbildung (TDD)
- [x] 03-03-PLAN.md: Texte DE/EN/FR und Owner-Fragen, Freigabe (Checkpoint)
- [x] 03-04-PLAN.md: Alle Seiten rendern, Seitenroute n
- [x] 03-05-PLAN.md: Geometrie und Index-Ablage (TDD)
- [x] 03-06-PLAN.md: DOCX/ODT-Textstrom mit Anker auf das Original, Metadaten-Hinweise
- [x] 03-07-PLAN.md: DOCX/ODT-Anzeigeregeln und vorbereitete Vorschau-Kandidaten
- [x] 03-08-PLAN.md: Hinweise in der PHP-App: Listen, Tabelle, ack-Prüfung
- [x] 03-09-PLAN.md: PDF-Weg mit allen gemessenen Fallgruben, Rundweg auf Pixelebene
- [x] 03-10-PLAN.md: Sammelbereich, Sprung, serverseitige Kenntnisnahme, Kataloge
- [x] 03-11-PLAN.md: Index-Kind mit Profil index
- [x] 03-12-PLAN.md: OCR-Kind je Seite mit Profil index_ocr
- [x] 03-13-PLAN.md: Runner-Einbindung, Antwortprüfung, Index-Lebensdauer, Server-Grenztor
- [x] 03-14-PLAN.md: Containerbelege und Profilmessung (Leiter)
- [x] 03-15-PLAN.md: Ende-zu-Ende-Lauf der Hinweise, Kanarienregel für den Index
- [x] 03-16-PLAN.md: Playwright-Raster und Vertragstor
- [x] 03-17-PLAN.md: Push, Messauswertung, Owner-Entscheide, RESIDUAL (Checkpoint)
- [x] 03-18-PLAN.md: Gemeinsame UI-Abnahme (Checkpoint)
**Research flag**: Abbildung DOCX/ODT-Fund auf Vorschau-Kästchen (Tabellen, Silbentrennung, Felder), Verfahren über Nachher-Rendering vorbereiten (Festlegung in Phase 7), Umgang mit unsichtbaren Inhalten.

### Phase 4: Testsatz, Leck-Zoo und Eval-Harness

**Goal**: Es gibt einen nachprüfbaren Maßstab für "nichts Geschwärztes steckt mehr drin": ein Leck-Zoo je Leckklasse aus fremden Werkzeugen und ein eigener Testsatz mit Leckrate als Hauptkennzahl, beides unabhängig von der späteren Umsetzung. Läuft begleitend ab Phase 1, muss vor Abschluss von Phase 6 fertig sein.
**Depends on**: Phase 1 (begleitend)
**Requirements**: LEAK-04, REL-01
**Success Criteria** (what must be TRUE):

  1. Der Leck-Zoo enthält je Leckklasse (u. a. Strukturbaum, ActualText, Seitenlabels, Ziele, Signatur, geteiltes Briefkopf-XObject, beschnittene Bilder, seltene Glyphen, MRC, Textfeld-Fallback, SmartArt, Diagramm-Cache, Datenbindung, Glossar, Kopf/Fuß-Varianten, ODT-Bedingungstext) Dateien mit Kanarienwerten, erzeugt mit Word, LibreOffice, Acrobat, qpdf oder Scannern, nicht mit dem eigenen Code.
  2. Die Positivkontrollen aus dem Spike (Overlay, inkrementelles Speichern) werden vom Harness als Leck erkannt.
  3. Der Harness berichtet Leckrate (Zeichen), Anteil Dokumente mit Leck, Recall je Kategorie, Format und Dokumenttyp sowie Recall nach Namensherkunft; ein Holdout-Teil stammt von anderer Hand und wird nur zum Gate geöffnet.
  4. Ein kleines lizenzfreies CI-Korpus liegt im Repo, große Korpora nur lokal mit sha256-Manifest.

**Plans**: 45/45 plans executed (04-24 bis 04-28 korrigieren das Konstruktionsgold nach 04-ANNOTATION.md, Befunde G-1 bis G-5; 04-21 schloss in Welle 16; 04-29 bis 04-36 entsperren den Abschluss nach 04-SECURITY.md vom 25.12.2026, Owner-Entscheid 25.12.2026, sechs Wellen; 04-37 bis 04-39 schließen die Lücke Z07 aus 04-VERIFICATION.md nach AR-04-08, drei Wellen; 04-40 klärt den Benachrichtigungs-Wettlauf aus Lauf 51801034504, außerhalb des Phasenziels; 04-41 entfernt nach Owner-Entscheid B1 vom 25.12.2026 den Klarnamen des Owners aus den Autorfeldern der eingefrorenen Word-Dateien, Welle 4)

Plans:
- [x] 04-01-PLAN.md: Werkzeuge und Pakete beschaffen (qpdf, JRE, vier Messpakete, Checkpoint)
- [x] 04-02-PLAN.md: Vertrag des Leck-Zoos: Klassen, Kanarienwerte, Nachweiskanaele, Manifest
- [x] 04-03-PLAN.md: Kennzahlen des Harness: Leckrate, Dokumentanteil, Recall
- [x] 04-04-PLAN.md: Namensgrundlage: acht Sprachraumgruppen mit belegter Herkunft
- [x] 04-05-PLAN.md: Oeffentliche Quellen des Testsatzes mit Lizenz und Rechtsgrund
- [x] 04-06-PLAN.md: Tresor des Holdouts: versiegeln, oeffnen, festlegen, protokollieren
- [x] 04-07-PLAN.md: Nachweiskanaele, ueber die jede Zoo-Datei ihre Klasse beweist
- [x] 04-08-PLAN.md: Schichtung und Bericht je Zelle
- [x] 04-09-PLAN.md: Deutscher Teil des Testsatzes: Echtstruktur mit Kunstpersonen
- [x] 04-10-PLAN.md: Leckklassen aus LibreOffice und qpdf
- [x] 04-11-PLAN.md: Leckklassen, die kein freies Werkzeug schreibt (SmartArt, Datenbindung) (geliefert: 9 von 11 Klassen; Z03 nach qpdf umgehängt, Owner 18.12.2026; Z07 docx_cropped_image offen mit AR-04-08 und FP-2)
- [x] 04-12-PLAN.md: Englischer und franzoesischer Teil des Testsatzes (D-04-04)
- [x] 04-13-PLAN.md: Erfolgskriterium 2: die beiden Positivkontrollen des Spikes (Checkpoint) (geliefert: Messseite E2, Z05 und P2 im Acrobat-Bruchstück eingefroren, Nachträge 22. und 23.12.2026; Containerbeleg Sandbox and network proof 51358712064)
- [x] 04-14-PLAN.md: MRC-Klasse ersatzweise pruefbar machen (kein Scanner, AR-04-01)
- [x] 04-15-PLAN.md: Leckklassen aus Acrobat, dem Werkzeug der Behoerden (Checkpoint) (Handrunde am 22.12.2026 gelaufen, Z19 und Z20 eingefroren, drei Befunde fuer Phase 5)
- [x] 04-16-PLAN.md: Erfolgskriterium 4: kleines Korpus im Repo, grosse nur lokal
- [x] 04-17-PLAN.md: Fremdmodell-Lauf bauen und trocken belegen
- [x] 04-18-PLAN.md: Erster Push der Phase und Containerbelege auf beiden Architekturen (Checkpoint)
- [x] 04-19-PLAN.md: O-04-01 entscheiden, Holdout ziehen und versiegeln (Checkpoint)
- [x] 04-20-PLAN.md: Fremdmodell-Lauf durchfuehren, einfrieren, auswerten (Checkpoint)
- [x] 04-21-PLAN.md: Phasenabschluss: Vollstaendigkeit, Erfolgskriterien, Schichtung (Checkpoint; Welle 16, nach 04-28)
- [x] 04-22-PLAN.md: Erfolgskriterium 3: Grundlauf des Harness ueber ein echtes Korpus
- [x] 04-23-PLAN.md: Zweites Push-Tor: Gate-Workflow, Holdout-Festlegung, Grundlauf (Checkpoint)
- [x] 04-24-PLAN.md: Erzeugerregeln des Golds: jedes Vorkommen, Umbruchform, G-3-Entscheid (Welle 11, nach 04-20, Checkpoint)
- [x] 04-25-PLAN.md: Leseform nach D-04-06, Gold der Form 2 für CI-Korpus und Entwicklungsteil (Welle 12, nach 04-24)
- [x] 04-26-PLAN.md: Holdout: Gold der Form 2, neues Siegel, neuer Pin statt ea207833 (Welle 13, nach 04-25, Checkpoint)
- [x] 04-27-PLAN.md: Neuauswertung von Lauf 2 ohne neuen Aufruf, G-4 und G-5 (Welle 14, nach 04-26, Checkpoint)
- [x] 04-28-PLAN.md: CI-Beleg des neuen Pins: Push-Tor, holdout-seal-2, Gate-Lauf (Welle 15, nach 04-27, Checkpoint)
- [x] 04-29-PLAN.md: Kein Test liest den Holdout: Entwicklungsteil-Leser, Laufzeitsperre mit Positivkontrolle, Beweislauf mit Köder (T-04-14 Abhilfe 1; Welle 1 der Entsperrung)
- [x] 04-30-PLAN.md: Drei Hinweise aus 04-SECURITY.md: Gate-Protokoll ohne Fingerabdruck, gate.yml wiegt vor dem Öffnen, canary.sh über die Schrittausgaben (Welle 1)
- [x] 04-31-PLAN.md: Pfad-Tor für den Klartext-Ordner des Holdouts mit Erlaubnisliste und Sperrvariable, Mutationsproben (T-04-14 Abhilfe 2; Welle 2, nach 04-29 und 04-30)
- [x] 04-32-PLAN.md: Wiederherstellung aus den Siegeln f0e9f00b und ea207833, Probemodus, Werkzeuge ohne Klartext-Ordner (Welle 3, nach 04-31)
- [x] 04-33-PLAN.md: Owner fährt die Wiederherstellungsprobe, Löschung des Klartext-Ordners, Nachprüfung (T-04-14 Abhilfe 3; Welle 4, nach 04-32, Checkpoint)
- [x] 04-34-PLAN.md: Mistral-Arm der lokalen Probe: Bedingungen in 04-TERMS.md, Entfernen nach Owner-Entscheid (Welle 3, nach 04-31, Checkpoint)
- [x] 04-35-PLAN.md: Buchführung FP-4: STATE, ROADMAP, Meilenstein v1.0, Frontmatter 04-13 und 04-15, WINDOWS.md (Welle 5)
- [x] 04-36-PLAN.md: Erneuter secure-phase-Durchgang mit threats_open 0, Push des Abschluss-SHA mit Owner-Freigabe (Welle 6, Checkpoint)
- [x] 04-37-PLAN.md: Z07 nachgemessen (Markerzeile sichtbar, Kontoname im Autorfeld), Owner-Entscheid, Neubau mit Word, Geometrietest ohne Engine, Containerfall mit Tesseract 5.5.0 und Leseschritt in sandbox.yml (Lückenschluss Welle 1, Checkpoint, Docker-Tor)
- [x] 04-38-PLAN.md: Regel der benannten Verweigerung, Wächter in python.yml, Eintrag docx_cropped_image mit allen Eintragstests in einem Commit, strenger Lauf Exit 0, Buchführung AR-04-08 und FP-2 (Lückenschluss Welle 2)
- [x] 04-39-PLAN.md: secure-phase, Push-Freigabe für genau einen SHA, Z07-Beleg am Runner auf amd64 und arm64, Übergabe an die Re-Verifikation (Lückenschluss Welle 3, Checkpoint)
- [x] 04-40-PLAN.md: Ursache des Benachrichtigungs-Wettlaufs (notification.spec.ts:62), Reproduktion in PHPUnit, Abhilfe nach Owner-Entscheid, Endzustand je Auftrag im Playwright-Fall (Lückenschluss Welle 1, Checkpoint, Docker-Tor)
- [x] 04-41-PLAN.md: Klarname des Owners aus den Autorfeldern (Owner-Entscheid B1): zehn Word-Dateien mit dem Rezept unter neutraler Identität neu gebaut, Klassen vorher und nachher gleich, Personenfeld-Positivliste, Namenswächter mit gesalzenen Digests, Push-Freigabe für genau einen SHA, Beleg auf amd64 und arm64 (Lückenschluss Welle 4, Checkpoints, kein Docker, kein Acrobat)
- [x] 04-42-PLAN.md: Backend löscht Arbeitsdateien weder zu früh noch gar nicht (CR-01 aus 04-40-REVIEW.md mit vier Nachbarwegen, LibreOffice-Profile, Löschaufträge bei knappem Speicher, zweite Linie im Container), alle Owner-Fragen zu 04-42 bis 04-45; vor Phase 5, Owner 26.12.2026 (Lückenschluss Welle 4, Checkpoint, kein Docker, kein Push)
- [x] 04-43-PLAN.md: Jeder Auftrag endet: Ordner gelöscht (WR-03), eigene Route für Löschaufträge, Frist mit stündlichem Auffangnetz (Lückenschluss Welle 4 neben 04-42, die Frist wartet auf die Owner-Antworten aus 04-42, Docker-Tor, kein Push)
- [x] 04-44-PLAN.md: Die Kopie hängt nicht, entsteht einmal, überschreibt und löscht nie eine fremde Datei (WR-02, SR-01 bis SR-03 aus 04-SECURITY.md); zurückgezogen wird nur, was derselbe Aufruf geschrieben hat (Lückenschluss Welle 5, Docker-Tor, kein Push)
- [x] 04-45-PLAN.md: README-Sätze zur Löschung in drei Sprachen, Schlusslauf auf drei Datenbanken und Nextcloud 33 bis 35, Zusammenspiel mit dem Backend; Zusammenführen auf main erst nach Code-Review und secure-phase über alle vier Pläne (Lückenschluss Welle 6, Docker-Tor, kein Push)

**Research flag**: Keiner in der Recherche; Herkunft und Lizenz der Zoo-Dateien und des Holdouts (FAU/ALeKS-Goldstandard am 07.11. abgelehnt). OWNER 07.11.: EIGENER GOLDSTANDARD aus öffentlichen Dokumenten (Urteile, Ratsvorlagen; Lizenz je Quelle prüfen, amtliche Werke § 5 UrhG). Holdout "von anderer Hand" = ZWEI fremde Modelle (Owner 07.11.: Gemini 3.1 Pro und GPT-6.1-sol über API, NICHT Claude, weil der Erkenner mit Claude gebaut wird), unabhängig, ohne Erkenner-Ergebnisse; Übereinstimmung gilt, Widersprüche entscheidet der Owner; nur zum Gate geöffnet. Modell, Version und Prompt werden festgeschrieben (reproduzierbar). Zusätzlich Stichprobe je Kategorie und Namensherkunft und Abgleich gegen die Kanarienwerte des Leck-Zoos. Nur öffentliche Dokumente an die APIs. Kosten ca. 8 bis 11 $ je Durchlauf (Stand 07.11.). Nutzungsbedingungen GEPRÜFT 07.11.: Gemini API Terms ("You may not use the Services to develop models that compete with the Services") und OpenAI Services Agreement ("use Output to develop artificial intelligence models that compete with OpenAI's products and services" verboten; Output gehört uns; keine Nutzung der API-Daten zum Training). Im EWR gelten bei Gemini die Paid-Regeln auch für die kostenlose Quote (keine Produktverbesserung mit unseren Daten). Folge: Auszeichnungen NUR zur Messung (Holdout/Gate). Für V2-01 (eigenes Modell) keine Modell-Auszeichnungen als Trainingsdaten, sondern eigene/menschliche Auszeichnung oder vorher rechtliche Klärung.

### Phase 5: Unabhängiger Leck-Prüfer

**Goal**: Jede Ausgabe wird von einem eigenständigen Prüfer kontrolliert, der andere Werkzeuge als die Schwärzung nutzt und bei jedem Fund die Ausgabe verhindert; er ist fertig und gegen den Leck-Zoo kalibriert, bevor die Schwärzung entsteht.
**Depends on**: Phase 3, Phase 4
**Requirements**: LEAK-01, LEAK-02, LEAK-03, LEAK-04 (Prüfer-Recall; der Zoo selbst ist in Phase 4 fertig)
**Success Criteria** (what must be TRUE):

  1. Ein AST-Test belegt, dass das Paket `leakcheck/` weder PyMuPDF noch Code aus Schwärzung, Erkennung oder Dokumentmodell importiert.
  2. Der Prüfer findet Kanarienwerte über zwei Text-Extraktoren mit unscharfem Abgleich, Rohsuche in allen Kodierungen (rekursiv in eingebetteten Containern), Revisionszählung, OCR mit unabhängigem Renderer, LibreOffice-Textexport und Positionsprüfung für kurze Werte.
  3. Der Mutationstest über den Leck-Zoo erreicht Prüfer-Recall 100 % je Leckklasse und ist als Gate in CI verankert.
  4. Findet der Prüfer etwas, entsteht keine Ausgabe, es gibt keinen Abschaltschalter, und das Ergebnis steht im Prüfergebnis für das Protokoll.

**Plans**: 34 plans in 13 Wellen (überarbeitet am 30.12.2026 nach dem Planabgleich und drei Planprüfungen, Owner-Entscheide D-05-08 bis D-05-15; je Welle höchstens ein Docker-Strang)

Plans:

- [ ] 05-01-PLAN.md: Sandbox von Dokumentmodell und PyMuPDF entkoppeln, Kindtabelle für Prüfer-Kinder, neue Profile mit Startwerten (Welle 1)
- [ ] 05-02-PLAN.md: pypdfium2 mit Hash sperren, Prüfer-Bibliotheken in die Laufzeit (Welle 1)
- [ ] 05-03-PLAN.md: PDF-Kleindateien für Text, Schriften und Struktur: gelöschte Seite, Anhänge, Altrevision ohne Größenschwelle, je Schicht ein eigener Fund (Welle 1)
- [ ] 05-04-PLAN.md: Textrunde für Fehlerkarten, Prüfwege und Hinweis bei fertiger Kopie DE/EN/FR (Welle 1, Owner-Freigabe)
- [ ] 05-05-PLAN.md: Modell des Prüfers, Lagewörter, Strukturwörter und Gründe, Deckungsregel mit erfüllbarer Kontrolle je Schicht, eigene Normalisierung (Welle 1)
- [ ] 05-19-PLAN.md: Mutationsbauer für den Leck-Zoo mit qpdf und ZIP-Ersetzung (Welle 1)
- [ ] 05-27-PLAN.md: Neue Wörter für Stufe und Gründe im Gleichstand auf beiden Seiten (Welle 1, Docker)
- [ ] 05-29-PLAN.md: Office-Kleindateien für DOCX und ODT (Welle 1)
- [ ] 05-06-PLAN.md: Importgrenze statisch und zur Laufzeit, Trennmatrix (Welle 2)
- [ ] 05-20-PLAN.md: Zoo-Zugang für jede Schicht, Marker zoo, Mutationen im Container (Welle 2, Docker)
- [ ] 05-28-PLAN.md: Alle Ströme der Datei entpacken, Art aus dem verweisenden Schlüssel, gezeichnet oder nicht; Malendes außerhalb der Seiten ist ein Fund (Welle 2)
- [ ] 05-32-PLAN.md: Kleindateien für Seiten: Lagen, Seitenarten, Bilder ohne sichtbaren Ort, gezeichnete Namen und Striche ohne Wort, die niemand sieht, je mit sauberem Gegenstück (Welle 2)
- [ ] 05-08-PLAN.md: Schicht pypdf, Anmerkungsfelder als eigene Quelle, jede Anmerkung und jeder Anhang ein Fund (Welle 3)
- [ ] 05-09-PLAN.md: Pixelschicht mit PDFium-Rendern und Tesseract in zwei Leserichtungen (Welle 3)
- [ ] 05-21-PLAN.md: Schichten pdfminer.six und PDFium-Text mit Positionen (Welle 3)
- [ ] 05-25-PLAN.md: Tabelle pii_job_checks und Schreiben des Prüfergebnisses in der PHP-App (Welle 3, Docker)
- [ ] 05-33-PLAN.md: Glyphen über die Zeichentabelle lesen, 0 bis 3 Zeichen je Kode, Lücken sind ein Fund (Welle 3)
- [ ] 05-07-PLAN.md: Rohschicht mit Strukturkontrolle, Glyphentext, Kodierungen, verborgenem Office-Text, jeder Anhang und jeder unbekannte Teil ein Fund (Welle 4)
- [ ] 05-11-PLAN.md: Abgleich, Positionsregel und Kontrolle im Kind, Bildtreffer ohne sichtbaren Ort zählen immer (Welle 4)
- [ ] 05-31-PLAN.md: Sichtbarkeitsprüfung: Gezeichnetes und Bildinhalt, die auf der Seite nicht zu sehen sind, stoppen die Ausgabe, auch ohne lesbares Wort (Welle 4)
- [ ] 05-12-PLAN.md: Bericht ohne Klartext mit Grund und Hinweisen, Zuordnung Schicht auf Prüfweg (Welle 5)
- [ ] 05-22-PLAN.md: Altrevisionen über die Kette der Querverweise statt über Zählen (Welle 5)
- [ ] 05-23-PLAN.md: Eingebettete Bilder einzeln und in jeder Ansicht lesen, PDF, DOCX, ODT (Welle 5)
- [ ] 05-10-PLAN.md: Office-Schicht mit LibreOffice-Textexport (Welle 6, Docker)
- [ ] 05-34-PLAN.md: Bildteil des Abgleichs: Zustand und Ort je Bild, Hinweis ohne lesbares Wort, Beschnitt in Office-Bildern (Welle 6)
- [ ] 05-13-PLAN.md: Ablaufsteuerung run_check, Schichtplan je Format, Urteil (Welle 7)
- [ ] 05-30-PLAN.md: Prüfergebnis vom Container zur PHP-App und in die Statusantwort (Welle 7, Docker)
- [ ] 05-14-PLAN.md: Prüfauftrag für die heutige Platzhalterdatei (Welle 8)
- [ ] 05-15-PLAN.md: Fehlerkarten, Hinweis bei fertiger Kopie und Fortschrittsstufe dreisprachig (Welle 8, Docker)
- [ ] 05-24-PLAN.md: Scharfer Anschluss im Runner, Fail-closed-Tor, Grenze der Ausgabegröße N-16 (Welle 9, Docker)
- [ ] 05-16-PLAN.md: Messungen im echten Jail, Grenzen, Laufzeit, Netzsperre (Welle 10, Docker)
- [ ] 05-18-PLAN.md: Schlusslauf am Zoo, Recall 100 % je Leckklasse und Kanal als Tor, gemessene Schwellen, Zählung je Grund (Welle 11, Docker)
- [ ] 05-17-PLAN.md: Code-Review, secure-phase vor dem ersten Push, Messlauf auf beiden Architekturen nach Freigabe, Owner-Entscheide, UI-Abnahme (Welle 12, Docker)
- [ ] 05-26-PLAN.md: Code-Review, secure-phase für die Änderungen seit 05-17, Verifikation, danach Push-Frage für genau einen SHA (Welle 13, Docker nur bei einer Behebung)

**Research flag**: pypdfium2 als unabhängiger Renderer (Positivkontrollen wiederholen), Regel für erlaubte Vorkommen abgelehnter gleicher Werte.

### Phase 6: Echte Schwärzung Text-PDF

**Goal**: Aus einer Text-PDF mit festgelegten Schwärzungsflächen (zunächst Gold-Spannen) entsteht eine neu geschriebene PDF, in der der unabhängige Prüfer nichts Geschwärztes mehr findet, weder im Text noch in Bildern, Vektoren, Struktur oder Altversionen.
**Depends on**: Phase 2, Phase 3, Phase 5
**Requirements**: RED-01, RED-02, RED-06, RED-07
**Success Criteria** (what must be TRUE):

  1. Für alle PDF-Leckklassen des Zoos meldet der Leck-Prüfer 0 Funde; Text, Bildpixel und Vektoren unter jeder Fläche sind entfernt, geteilte XObjects und Bilder je Seite entflochten, Fonts neu untersetzt, die Datei hat genau eine Revision.
  2. Metadaten, XMP, Kommentare, Formulare, Anhänge, JavaScript, Lesezeichen, Seitenlabels, benannte Ziele, Strukturbaum und ActualText sind entfernt, die Dokument-ID ist neu; die Ausgabe ist als "nicht barrierefrei" ausgewiesen.
  3. Balken haben standardmäßig eine gerundete Breite; die Rechtsgrundlage kann optional im Balken stehen.
  4. Der Modus "Höchste Sicherheit" rastert die Seiten und legt frische OCR an, ist nur bewusst wählbar, erklärt seine Folgen und ist im Dateinamen kenntlich.
  5. Der Leck-Prüfer aus Phase 5 prüft die echte Ausgabe-PDF statt der Platzhalterdatei: verbotene Werte und erlaubte Vorkommen kommen aus den Schwärzungsflächen, erwartete Wörter und die Angaben zu leeren, textfreien und wortlosen Seiten aus dem Index; die Ableitung für die Platzhalterdatei ist entfernt, und ein Test scheitert, wenn eine Ausgabe ohne diesen Auftrag freigegeben wird (Owner 30.12.2026, D-05-10).
  6. Die Ausgabe enthält keine einzige Anmerkung mehr, auch keine Links; jede übrige stoppt die Ausgabe (Owner 30.12.2026, D-05-11).
  7. Die Grenze der Ausgabegröße zwischen Container und PHP-App (heute 32 MiB, N-16) ist an echten Ausgaben gemessen, vom Owner in der Höhe entschieden und auf beiden Seiten gleich; eine zu große Ausgabe endet mit der Meldung aus Phase 5.
  8. Anhänge werden immer selbst aus der Kopie entfernt, das Original bleibt unverändert; Namen und Zahl der entfernten Anhänge stehen für Prüfseite und Protokoll bereit. Bleibt einer übrig, stoppt der Leck-Prüfer die Ausgabe (Owner 30.12.2026, D-05-14).
  9. Die Schwärzung entfernt selbst, was gezeichnet, aber auf keiner Seite zu sehen ist: unsichtbaren und verdeckten Text, verdeckte Umrisse, den Teil eines Bildes, den die Seite nicht zeigt (unter einer Fläche, neben der Seite, weggeschnitten, durchsichtig), nie gezeichnete Formulare und Bilder, Bilder in Kachelmustern, Inhalte ausgeblendeter Ebenen und Ströme, auf die keine Seite zeigt. Der Prüfer stoppt jeden Rest davon, auch ohne erkannten Wert (05-28, 05-31); wie oft das an echten Unterlagen anschlägt, steht mit Zahlen in den Messwerten aus 05-18. Als leer gilt eine Seite im Prüfauftrag nur, wenn sie auch kein Bild trägt; Seiten mit Bild, aber ohne Wort stehen als wortlos darin.
  10. Der Prüfauftrag nennt jede freigegebene Schwärzungsfläche mit Seite und Rechteck, auch die ohne erkannten Text (Unterschrift, Foto, Handschrift). An jeder Fläche ist das Seitenbild der Ausgabe einfarbig bis auf den erlaubten Balkentext; eine vergessene Fläche stoppt die Ausgabe. Belegt an einer sichtbaren Unterschrift in einem sonst lesbaren Scan, einmal geschwärzt und einmal vergessen. Vorher kann der Prüfer das nicht: ein verbotener Wert in Phase 5 ist immer Text (dritte Planprüfung, 30.12.2026).

**Plans**: TBD
**Research flag**: MuPDF-Verhalten bei geteilten Form XObjects, `BDC`-ActualText, `subset_fonts` nach Schwärzung, Strukturbaum nach `apply_redactions` (mit Zoo-Dateien klären).

### Phase 7: Echte Schwärzung DOCX/ODT und Ausgabe-PDF

**Goal**: Aus DOCX und ODT entsteht eine geschwärzte Office-Datei und immer zusätzlich ein neu geschriebenes PDF; beide bestehen den Leck-Prüfer, und ein Ende-zu-Ende-Lecktest über alle Formate sichert das in jedem Build.
**Depends on**: Phase 6
**Requirements**: RED-03, RED-04, RED-05, REL-02
**Success Criteria** (what must be TRUE):

  1. Für alle DOCX/ODT-Leckklassen des Zoos (Änderungen, Kommentare, verborgener Text, Kopf/Fuß aller Varianten, Fußnoten, Felder, Textfeld-Fallback, Datenbindung, customXml, Glossar, Metadaten, Vorschaubilder, Bild-EXIF und Beschnitt, Links, ODT-Bedingungstext und Benutzerfelder) meldet der Prüfer in Office-Datei und Ausgabe-PDF 0 Funde.
  2. Diagramme, SmartArt und OLE-Objekte fehlen in der Ausgabe und werden dem Nutzer gemeldet.
  3. Aus DOCX/ODT entsteht über LibreOffice headless ein getaggtes, barrierefreies PDF; eine Flächenschwärzung auf DOCX/ODT ergibt nur eine PDF-Ausgabe (Ausnahme: Fläche auf eingebettetem Bild), gesetzt auf dem Nachher-Rendering.
  4. Der Ende-zu-Ende-Lecktest über Text-PDF, DOCX und ODT läuft in CI und blockiert jedes Store-Release bei einem Leck.
  5. Office-Datei und Ausgabe-PDF laufen beide durch den Leck-Prüfer aus Phase 5 mit dem Auftrag aus den echten Schwärzungen; das von LibreOffice erzeugte PDF trägt keine Anmerkungen, auch keine Links (D-05-10, D-05-11). Die Office-Datei gilt nur zusammen mit ihrem PDF als sauber: was in ihr über einem Bild liegt oder ein Bild über seine Form beschneidet, sieht der Prüfer nur dort; stoppt eine der beiden, geht keine hinaus. Bilder, die der Prüfer nicht lesen kann (EMF, WMF und ähnliche), werden vor der Ausgabe umgewandelt oder entfernt und dem Nutzer gemeldet, sonst hält der Prüfer die Ausgabe an.
  6. Was ein Bild oder ein Office-Paket neben dem Sichtbaren mitführt, ist vor der Ausgabe entfernt: Vorschaubild der Datei, Farbwerte unter Durchsicht, eingebettete Vorschau in JPEG, weitere Einzelbilder, der abgeschnittene Rand eines Bildes (an den Pixeln, nicht über das Beschnittmaß), Formen und Flächen über einem Bild samt dem Bildinhalt darunter, verborgener Text und unbekannte Teile im Paket. Der Prüfer stoppt jeden Rest (05-07, 05-23, 05-34). Ob er für ein sichtbar abgelehntes Wort in einem Office-Bild eine Ortsangabe bekommt, entscheidet der Owner in 05-17 (Frage E9).

**Plans**: TBD
**Research flag**: Feldaktualisierung in LibreOffice, Textfeld-Fallback, PDF/UA-Export im Container, Flächen-Verfahren über Nachher-Rendering.

### Phase 8: Erkennung

**Goal**: Die App schlägt lokal und mit gemessener Qualität vor, was personenbezogen ist: gründlicher Modus als Standard, deutsche IDs mit Prüfziffer, drei Konfidenzstufen, Funde gebündelt zu Entitäten, Amtsträger erkannt aber geschwärzt, alles innerhalb der RAM-Grenzen.
**Depends on**: Phase 3, Phase 4
**Requirements**: DET-01, DET-02, DET-03, DET-04, DET-05, DET-06, DET-07, DET-08, DET-09, RES-01, RES-03
**Success Criteria** (what must be TRUE):

  1. Im gründlichen Modus liegt die Personen-Leckrate auf dem DE-Testsatz höchstens bei 1,1 % der PII-Zeichen (Gate in CI); der Schnellmodus ist nur bewusst wählbar und zeigt einen Hinweis auf die höhere Leckrate.
  2. IBAN, Steuer-ID, Steuernummer, Personalausweis, Pass, RV-Nummer, KVNR und Kfz-Kennzeichen (auch mit Leerzeichen) werden erkannt, ebenso Telefon, E-Mail, Anschrift und Geburtsdatum mit Kontextwort; Fristdaten, Aktenzeichen und PLZ ohne Anschrift werden nicht markiert; Daten ohne Kontextwort in einer Personenzeile erzeugen den Hinweis "Datum in Personenzeile", Art.-9-Begriffe und Beruf neben Name erzeugen Hinweise.
  3. Jeder Fund trägt eine Stufe hoch, mittel oder niedrig, niedrige werden nie automatisch angenommen; "Herr Müller", "Müller" und "M." bilden eine Entität; Namen, die zugleich Wörter sind, werden gesondert behandelt; Amtsträger erscheinen als eigene Kategorie (Bearbeiter im Vorgang, sonstige Bedienstete), sind aber vorbelegt geschwärzt.
  4. Lange Texte werden mit Überlappung gestückelt; ein Test mit stillem Abschneiden durch ein Modell schlägt als Fehler fehl.
  5. Modelle liegen mit festem sha256 im persistenten Speicher (DE-Stapel beim Einrichten, Admin-Ablage möglich); der RAM-Wächter lässt Erkenner und LibreOffice nie gleichzeitig laufen, der Erkenner bleibt warm, solange Arbeit ansteht, und endet im Leerlauf.
  6. Das Erkennungskind setzt seine torch-Threadzahl direkt nach dem torch-Import über `hardware.apply_worker_threads` aus dem vom Elternprozess berechneten `OMP_NUM_THREADS` (kein `OMP_THREAD_LIMIT` in seiner Umgebung; der AST-Wächter `test_torch_threads_guard.py` lässt kein Modul mit torch-Import ohne diesen Aufruf durch); das CI-Tor `test_detect_finds_the_name_in_time_on_every_architecture` läuft gegen das echte Erkennungskind auf amd64 und arm64 (Beleg: mit `OMP_THREAD_LIMIT=1` hing detect auf arm64, ohne die Grenze rund 230 ms Extraktion, Sandbox-Lauf 44221141543, deferred-items 02-16).

**Plans**: TBD
**Research flag**: Keiner ausdrücklich (Spike-Stapel gemessen); offen bleiben Linux-RSS des Stapels im Container und Owner-Entscheid OCR-Zweitkanal je Seite im gründlichen Modus (nach Messung im Testsatz).

### Phase 9: Prüfseite

**Goal**: Ein Nutzer prüft alle Vorschläge auf einer eigenen, barrierefreien Seite der PHP-App: er sieht, was gefunden wurde, entscheidet einzeln oder gesammelt, ergänzt eigene Schwärzungen und sieht vorab das Ergebnis.
**Depends on**: Phase 3, Phase 8 (kann mit Fake-Funden parallel zu Phase 8 beginnen)
**Requirements**: REV-01, REV-02, REV-03, REV-04, REV-05, REV-06, REV-07, REV-08
**Success Criteria** (what must be TRUE):

  1. Ein Nutzer sieht Seitenübersicht mit Fundmarkern, Seitenbild mit Kästchen und eine Entitätenliste nach Kategorie mit Zähler; Hinweise wie "verborgener Text", "nicht angezeigte Fußzeile" und "Metadaten" sind sichtbar.
  2. Ein Nutzer nimmt Funde an, lehnt sie ab oder markiert sie als unsicher, einzeln und "für alle gleichen Funde"; die Sammelannahme gilt nur für hohe Konfidenz, verlangt eine Anzahl-Bestätigung und lässt sich rückgängig machen.
  3. Ein Nutzer sucht Text oder Muster und schwärzt alle Treffer inklusive Umlaut-Varianten, Zeilenumbruch und Silbentrennung; er markiert Text von Hand und zieht Flächen bis zur ganzen Seite, auch per Tastatur; er schaltet zwischen Original und Ergebnis-Vorschau um.
  4. Die Seite ist vollständig per Tastatur mit Legende bedienbar (Einbuchstaben-Kürzel nur bei Fokus in der Liste oder abschaltbar), bietet eine zugängliche Textansicht, unterscheidet Kategorien nie nur über Farbe und besteht WCAG 2.1 AA / BITV 2.0 (axe plus manueller Durchgang, Playwright 3 Breiten hell/dunkel).
  5. Arbeiten zwei Personen gleichzeitig, wird der Konflikt erkannt (Revision, 409); Fundtext erscheint nie ungeschützt im HTML (kein `v-html`, Test mit Skript im Dokument).
  6. Der Prüfauftrag des Leck-Prüfers entsteht aus den Entscheiden der Prüfseite: jedes angenommene Vorkommen ist verboten, jedes abgelehnte erlaubt (D-05-02); ohne vollständigen Auftrag entsteht keine Ausgabe, und ein Test hält das fest (Owner 30.12.2026, D-05-10). Die Karten aus Phase 5 führen von der Meldung auf die betroffene Seite zurück.
  7. Hat die Datei Anhänge, nennt die Prüfseite sie vor der Freigabe mit Namen und sagt, dass sie nicht in die Kopie übernommen werden; der Nutzer kann einen Anhang als eigene Datei speichern und genauso prüfen lassen (Owner 30.12.2026, D-05-14).

**Plans**: TBD
**UI hint**: yes
**Research flag**: Standardmuster (Nextcloud-Vue-Komponenten, UI-Ablauf nach Owner-Regel: DESIGN.md, nextcloud-ui, Varianten, Playwright). Kleiner Nutzertest der Prüfseite vor Release vormerken.

### Phase 10: Freigabe und Ablage

**Goal**: Nach Prüfung und Freigabe entsteht die geschwärzte Kopie neben dem Original, aber erst nach bestandener Nachprüfung; der Klartext-Prüfzustand verschwindet nachweislich, und kein Inhalt verlässt den Server.
**Depends on**: Phase 6, Phase 7, Phase 9
**Requirements**: FLOW-01, FLOW-02, FLOW-03, FLOW-04, FLOW-05, FLOW-06, PLAT-04, ADM-02
**Success Criteria** (what must be TRUE):

  1. Ein Auftrag durchläuft Entwurf, geprüft und freigegeben mit Prüfer und Zeitstempel; bei Vier-Augen-Pflicht gibt nur eine zweite Person aus der Freigabegruppe mit Leserecht frei, nie der Prüfer selbst, und die Freigabe gilt genau für einen Entscheidungsstand (Änderung danach verlangt neue Freigabe).
  2. Vor der Freigabe sieht der Freigeber eine Zusammenfassung dessen, was nicht geschwärzt wird (z. B. N Amtsträger).
  3. Erst nach Freigabe und bestandener Nachprüfung liegt die Kopie neben dem Original im Namen des Auftraggebers (`_geschwärzt`, `_redacted`, `_caviardé`, `_pseudonymisiert`); nichts wird überschrieben, das Original bleibt unverändert; ein geteilter Zielordner verlangt eine Bestätigung, Personenbezug in Dateiname oder Ordnerpfad wird gewarnt.
  4. Der Prüfzustand mit Klartext liegt nur im Container-Volume und wird nach 14 Tagen (verlängerbar), bei Veröffentlichung, Abbruch, Löschen oder Ändern des Originals gelöscht; der Kanarien-Scan in CI findet keinen Fundtext in Nextcloud-DB, Logs oder Volume nach dem Löschen.
  5. Der Admin stellt Vier-Augen-Pflicht, Freigabegruppe, Rechtsrahmen, Standardmodus und Lebensdauer ein; ein CI-Lauf des ganzen Pfads (Erkennung, Schwärzung, Nachprüfung) im Container ohne Netz gelingt, einzige ausgehende Verbindung ist der Modell-Download mit festem sha256 von der Host-Allowlist.

**Plans**: TBD
**UI hint**: yes
**Research flag**: Versions-API NC 33 bis 35, Erkennung geteilter Zielordner.

### Phase 11: Rechtsgrundlagen und Protokoll

**Goal**: Jede Schwärzung trägt eine nachvollziehbare Rechtsgrundlage, und die Behörde erhält ein Protokoll und eine Begründungsliste für den Bescheid, ohne dass darin personenbezogene Daten stehen. Damit ist der Kernwert für Text-PDF, DOCX und ODT vollständig.
**Depends on**: Phase 10
**Requirements**: LEGAL-01, LEGAL-02, LEGAL-03, LEGAL-04, LEGAL-05
**Success Criteria** (what must be TRUE):

  1. Ein Nutzer wählt je Schwärzung eine Rechtsgrundlage aus dem Satz (vorbelegt IFG Bund und Veröffentlichung von Entscheidungen, dazu UIG und VIG) und vergibt für bewusstes Nicht-Schwärzen ein eigenes Label (z. B. § 5 Abs. 4 IFG), das protokolliert wird.
  2. Der Admin wählt beim Einrichten den Rechtsrahmen und passt Sätze je Behörde an; Länder-Sätze sind als "juristisch ungeprüft" gekennzeichnet, ein Hinweis "keine Rechtsberatung" ist sichtbar.
  3. Über die Prüfseite (nicht neben der Kopie) ruft ein Berechtigter das Schwärzungsprotokoll als PDF und JSON ab: Dateihashes, Prüfer, Freigeber, Modus, je Schwärzung lfd. Nr., Seite, Kategorie, Rechtsgrundlage, Herkunft, Konfidenz, Ergebnis der Nachprüfung, Modellversionen; ein Kanarien-Test belegt, dass weder Klartext noch Hashes einzelner Werte darin stehen.
  4. Eine Begründungsliste für den Bescheid (Seite, Umfang, Rechtsgrundlage, Kurzbegründung) entsteht als eigene Datei.

**Übergabe aus Phase 5**: Das Ergebnis der Nachprüfung liegt je Auftrag in der Tabelle `pii_job_checks` (Urteil, Schicht mit Fassung, Prüfweg, Seite, Kategorie, Anzahl); das Protokoll nennt dort die Einzelheiten, die Meldung nur die drei Prüfwege (D-05-07, D-05-12).

**Plans**: TBD
**UI hint**: yes
**Research flag**: Juristisches Gegenlesen der Label-Sätze (Bund HIGH, Länder LOW bis HIGH gemischt) vor Store.

### Phase 12: Scans und OCR

**Goal**: Gescannte PDFs werden lokal per OCR erkannt, geprüft und so geschwärzt, dass weder Pixel noch alte oder neue Textebene den geschwärzten Inhalt enthalten.
**Depends on**: Phase 8, Phase 9, Phase 11
**Requirements**: SCAN-01, SCAN-02, SCAN-03, SCAN-04
**Success Criteria** (what must be TRUE):

  1. Ein Nutzer startet eine gescannte PDF (deu, eng, fra) und sieht die OCR-Qualität je Seite; Seiten mit schlechter Qualität verlangen eine Sichtung, bevor freigegeben werden kann.
  2. Kästchen auf der Prüfseite und Schwärzungsflächen stammen aus derselben eigenen OCR, auch bei gedrehten und schiefen Seiten (Rundweg-Test), und werden erweitert.
  3. Die Ausgabe hat die alte Textebene verworfen, die Pixel unter jeder Fläche ersetzt (Pixelprüfung je Balken) und eine neue OCR-Ebene aus dem geschwärzten Bild; der Leck-Prüfer findet in Scan-Dateien des Zoos (inkl. MRC) 0 Funde.
  4. Prüfziffer-Erkenner melden auf Scans auch Kandidaten mit fehlerhafter Prüfziffer als "niedrig".

**Plans**: TBD
**UI hint**: yes
**Research flag**: Komplett offen, Messung Pflicht: OCR-Qualität deutscher Behördenscans, MRC-Masken, Laufzeit, Glyphenpositions-Leck (PoPETs 2023), ggf. `tessdata_best`. Echte Scans verschiedener Hersteller vorher in den Zoo.

### Phase 13: Pseudonymisierung

**Goal**: Ein Nutzer wählt statt Balken gleichwertig Pseudonyme und erhält ein lesbares Dokument, in dem jede Person über alle Varianten dasselbe, nicht rückführbare Pseudonym trägt und kein Originalwert mehr steht.
**Depends on**: Phase 6, Phase 7, Phase 8, Phase 9
**Requirements**: PSEU-01, PSEU-02, PSEU-03, PSEU-04, PSEU-05
**Success Criteria** (what must be TRUE):

  1. Ein Nutzer wählt "Pseudonymisieren" gleichwertig zu "Schwärzen"; die UI sagt "pseudonymisiert", nie "anonymisiert".
  2. Jede Entität bekommt über alle Varianten ein konsistentes Pseudonym aus fortlaufenden Buchstaben je Kategorie nach erstem Auftreten ("A.", "B.", "A-Stadt", "A GmbH"); ein Buchstabe gleich der echten Initiale wird übersprungen, nichts wird aus Hash oder Name abgeleitet, es gibt keine Option mit echten Initialen.
  3. Schemata gibt es in DE, EN und FR, Flexion (Genitiv, "Herrn", "-sche", Bindestrich, französische Elision) bleibt grammatisch korrekt (Testsätze).
  4. Ein Nutzer verknüpft und trennt Entitäten, Pseudonyme werden neu vergeben; unsichere Zuordnungen erscheinen als Fund "Zuordnung prüfen".
  5. Die Positivprüfung findet jedes Pseudonym in der Ausgabe, der Leck-Prüfer keinen Originalwert; nach der Löschung des Prüfzustands existiert keine gespeicherte Zuordnung.

**Plans**: TBD
**UI hint**: yes
**Research flag**: Ersatztext im PDF bei längeren Pseudonymen (Base-14-Font, Längenprüfung), Flexionsregeln, Initialen-Cluster (Spike 73 %).

### Phase 14: EN/FR auf DE-Niveau

**Goal**: Englische und französische Dokumente werden mit derselben gemessenen Sorgfalt erkannt wie deutsche.
**Depends on**: Phase 4, Phase 8
**Requirements**: DET-10
**Success Criteria** (what must be TRUE):

  1. Aktenzeichen, Anschriften und IDs in EN und FR werden mit eigenen Regeln erkannt (Testsätze je Sprache).
  2. EN- und FR-Modelle werden bei Bedarf mit festem sha256 nachgeladen, das französische Modell zur Laufzeit (LGPL-LR), nie im Image.
  3. Die Leckrate je Sprache ist gemessen und als Gate in CI festgehalten; ein Rückschritt lässt den Build fehlschlagen.

**Plans**: TBD
**Research flag**: Keiner ausdrücklich; Testmaterial EN/FR und Lizenzprüfung `fr_core_news_lg` (LGPL-LR) vor dem Plan klären.

### Phase 15: Release-Härtung und Volltest

**Goal**: Vor dem Store-Release ist belegt, dass Sicherheit, Tempo und Sprache auf beiden Architekturen stimmen, und alle Funktionen und Meldungen in DE, EN und FR sind gemeinsam mit dem Owner abgenommen.
**Depends on**: Phase 11, Phase 12, Phase 13, Phase 14
**Requirements**: ADM-01, REL-03, REL-04, REL-05, I18N-01
**Success Criteria** (what must be TRUE):

  1. Der Admin sieht Zustand beider Apps, Modelle, Warteschlange und Fehlgründe ohne Dateinamen und ohne Inhalt.
  2. Image-Größe, RAM und Laufzeit je Seite sind im Container auf amd64 und arm64 gemessen und dokumentiert; Fortschrittsanzeige und Gates halten auf beiden Architekturen.
  3. Das Sicherheitsaudit mit Negativtests (Rechteentzug, Etag-Wechsel, Download-Sperre, Zweitprüfer ohne Zugriff) und der Integrationstest mit Versionen-App und Findling sind grün; das Holdout-Gate ist bestanden.
  4. Alle nutzersichtbaren Texte, Pseudonym-Schemata, Protokoll und README liegen in DE, EN und FR im Gleichstand; das Sprach-Gate in CI findet keine fehlenden Texte, ASCII-Ersatzumlaute, Gedankenstriche oder Emojis.
  5. Die gemeinsame UI-Abnahme per Playwright (3 Breiten, hell/dunkel) und der große Volltest DE/EN/FR sind mit dem Owner abgeschlossen.
  6. Kein Store-Release ohne bestandene lokale Messung mit echtem Material: echte Scans und echte, öffentlich zugängliche Behördendateien (Owner-Regel 28.11.2026) laufen nur lokal durch Erkennung, Schwärzung und Leck-Prüfer, die Leckrate ist 0, und im Repo steht das Ergebnis nur als Zählung (hartes Release-Tor, Owner 25.12.2026, AR-04-06 in 04-ACCEPTED-RISKS.md).

**Plans**: TBD
**UI hint**: yes
**Research flag**: Standardmuster (AVS-Gates, Release-/Zertifikats-Pipeline); arm64-Tempo (GLiNER2 auf Cortex-A76) ungemessen.

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 → 13 → 14 → 15. Phase 4 läuft begleitend ab Phase 1 und muss vor Abschluss von Phase 6 fertig sein; die `logic/`-Teile von Phase 8 können offline gegen Spike-Daten vorgezogen werden; Phase 9 kann mit Fake-Funden parallel zu Phase 8 beginnen; Phase 14 hängt nur an Phase 4 und 8.

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Zwei-App-Gerüst und Integrationsbeweis | 21/21 | Complete | 2026-11-15 |
| 2. Sicherer Dateieingang und Kindprozess-Sandbox | 41/41 | In Progress|  |
| 3. Positionsindex und Dokumentmodell | 17/18 | In Progress|  |
| 4. Testsatz, Leck-Zoo und Eval-Harness | 45/45 | Complete | 2026-12-30 |
| 5. Unabhängiger Leck-Prüfer | 0/27 | Planned | - |
| 6. Echte Schwärzung Text-PDF | 0/TBD | Not started | - |
| 7. Echte Schwärzung DOCX/ODT und Ausgabe-PDF | 0/TBD | Not started | - |
| 8. Erkennung | 0/TBD | Not started | - |
| 9. Prüfseite | 0/TBD | Not started | - |
| 10. Freigabe und Ablage | 0/TBD | Not started | - |
| 11. Rechtsgrundlagen und Protokoll | 0/TBD | Not started | - |
| 12. Scans und OCR | 0/TBD | Not started | - |
| 13. Pseudonymisierung | 0/TBD | Not started | - |
| 14. EN/FR auf DE-Niveau | 0/TBD | Not started | - |
| 15. Release-Härtung und Volltest | 0/TBD | Not started | - |

---
*Roadmap created: 2026-11-07*
