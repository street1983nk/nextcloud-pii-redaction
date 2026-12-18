# Übernahmen von Wettbewerbern

Was andere Apps besser oder zuerst gelöst haben und bei uns einziehen soll. Je Eintrag: Herkunft,
Lizenzlage, warum es bei uns zählt, und die Phase, in der es umgesetzt wird. Owner-Auftrag vom
18.12.2026: "Wenn sie was haben was für uns nützlich ist übernehmen wir es."

## Filinq (ConductionNL/filinq, DocuDesk)

- **Was es ist** (geprüft am 18.12.2026): Nextcloud-PHP-App mit Vue-2-Oberfläche, Pflichtabhängigkeit
  OpenRegister, Entitätserkennung über Presidio oder OpenAnonymiser. Schwerpunkt ist die
  Veröffentlichungsfreigabe nach dem niederländischen Wet Open Overheid, also Widerspruchsfrist,
  Einspruchsverwaltung und Freigabeentscheidung, dazu Metadaten-Anreicherung.
- **Lizenz: EUPL-1.2**, Datei im Repo, 13792 Byte, von GitHub als `EUPL-1.2` erkannt. Artikel 5
  (Compatibility clause) erlaubt die Verbreitung eines abgeleiteten Werks unter einer kompatiblen
  Lizenz, und der Anhang listet in Zeile 177 ausdrücklich "GNU Affero General Public License (AGPL)
  v. 3". Unsere App ist AGPL-3.0-or-later, also ist **auch Code-Übernahme zulässig**, mit
  Urheberrechtsvermerk, Herkunftsangabe und Bereitstellung des Quellcodes. Wird Code übernommen,
  gehört der Vermerk in `THIRD-PARTY.md` und in den Kopf der betroffenen Datei.
- **Was dort NICHT zu holen ist**: die Schwärzung selbst. Ihre eigene Doku sagt wörtlich "Filinq does
  not rewrite tags itself. Whether tags survive depends on OpenRegister's redaction engine"
  (`docs/features/accessible-redaction-output.md`). Eine Suche im ganzen Repo nach Leck, Rest oder
  Nachprüfung der Schwärzung ergibt null Treffer; ihre Verifikation betrifft Signaturen.

### A-01: Verbots-Tor vor der Ausführung (serverseitig)

- **Herkunft**: `docs/features/anonymisation-prohibition-gate.md`.
- **Was es tut**: Nachdem der Mensch ausgewählt hat, was geschwärzt wird, und bevor der Auftrag
  ausgeführt wird, prüft der Server gegen eine Verbotsliste. Jeder Treffer oberhalb einer
  Vertrauensschwelle (dort 0,85), den der Mensch **abgewählt** hat, bricht den Auftrag mit einem
  Fehler ab und wird benannt. Das Tor ist nur lesend und hängt an keinem Freigabeprozess.
- **Warum es bei uns zählt**: Unsere Prüfseite lässt den Menschen entscheiden, und genau dort fehlt
  heute der Riegel. Wer einen Fund abwählt, der nach Regel zwingend verdeckt werden muss, bekommt
  keinen Widerspruch. Das ist dieselbe Lücke, gegen die unser fail-closed-Prinzip sonst überall
  arbeitet, nur an der Stelle, an der ein Mensch irrt statt einer Maschine.
- **Phase**: 10 (Freigabe und Ablage), zusammen mit dem Freigabeweg. Der Katalog der Pflichtarten
  braucht einen Owner-Entscheid (welche Kategorien sind nie abwählbar).

### A-02: Zustand der Barrierefreiheit nach der Schwärzung

- **Herkunft**: `docs/features/accessible-redaction-output.md`.
- **Was es tut**: Jede geschwärzte Kopie trägt einen Zustand mit vier Werten, erhalten,
  verschlechtert, nicht anwendbar, unbekannt, dazu die Zahl der Tags vorher und nachher und den
  Grund für Verluste. Wenn veraPDF vorhanden ist und die Kopie PDF/UA behauptet, wird die Behauptung
  geprüft. Vor der Herausgabe entscheidet eine Einstellung, ob eine verschlechterte Kopie nur eine
  Warnung bekommt oder die Herausgabe blockiert.
- **Der Satz, der es trägt**: "Unknown counts as degraded: a copy nobody checked is not called
  accessible." Das ist unser fail-closed in einer Zeile, und es gehört in unsere Texte.
- **Warum es bei uns zählt**: Behörden geben nach IFG heraus und unterliegen der BITV. Eine
  geschwärzte Kopie, die kein Vorlesewerkzeug mehr lesen kann, ist für sie ein neues Problem, das wir
  heute stillschweigend erzeugen können: `apply_redactions` kann den Strukturbaum beschädigen, und
  wir messen das nirgends.
- **Phase**: 6 (echte Schwärzung Text-PDF) misst den Zustand, 10 entscheidet über Warnung oder
  Blockade. Berührt die geplante eigene App PDF Accessibility, ersetzt sie aber nicht.

### Bewusst NICHT übernommen

- Die Fristen und Einspruchsverwaltung nach Wet Open Overheid: niederländisches Recht. Ein deutsches
  Gegenstück wäre ein eigenes Vorhaben, kein Einbau.
- Metadaten-Anreicherung mit Schlagworten und Themen: macht bei uns Findling.
- Bindung an OpenRegister: widerspricht dem Versprechen, dass die Installation ohne weitere Apps
  auskommt.

## text_anonymizer (nextcloud/text_anonymizer)

- **Was es ist** (geprüft am 18.12.2026): die offizielle Nextcloud-ExApp, Python, die PII in Text und
  Textdateien erkennt und ersetzt. Presidio mit dem GLiNER-PII-Modell, spaCy als Rückfall, also
  derselbe Erkennerstapel wie bei uns. Drei TaskProcessing-Aufgaben (erkennen, ersetzen, enthält
  PII?), Dateiaktionen für einzelne Dateien und ganze Ordner, Pseudonymisierung mit Zuordnungsdatei.
- **Lizenz: AGPL-3.0-or-later** (SPDX-Kopf der README, REUSE-Stil). Dieselbe Lizenz wie unsere App,
  Code-Übernahme also ohne Lizenzbruch; Urheberrechtsvermerk von Nextcloud GmbH und Mitwirkenden
  mitführen.
- **Unsere Notiz vom 09.11.2026 ist überholt.** Dort steht "nur EN, nur Klartext". Die App kann
  inzwischen Englisch und Deutsch, hat Ordneraktionen, Pseudonymisierung und eine
  Administrationsoberfläche. Nur Klartext stimmt weiter: kein PDF, kein DOCX, keine Positionen, kein
  Nachweis, dass im Ergebnis nichts mehr steckt. Die Abgrenzung bleibt also, der Rückstand nicht.

### A-03: Eine Erlaubnisliste, die ein gepflanztes Geheimnis durchlässt, wird verworfen

- **Herkunft**: Abschnitt `TEXT_ANONYMIZER_ALLOW_PATTERNS` der README.
- **Was es tut**: Der Admin darf Muster angeben, die einen Fund stehen lassen, etwa Firmennamen. Vor
  der Übernahme prüft die App jedes Muster gegen einen eigenen Beispieltext, in dem erfundene Namen,
  Kartennummern, IBANs, Telefonnummern, IP-Adressen und Ziffernfolgen gepflanzt sind. Lässt das
  Muster eines davon durch, wird es mit einer Warnung verworfen. Ebenso verworfen: Muster, die auf
  beliebigen Text passen (`.*`, `\w+`, `(Inc\.)?`), und Muster, die auf einem Text zu lange brauchen.
- **Warum es bei uns zählt**: Wir werden eine Erlaubnisliste brauchen, spätestens wenn Behörden
  Firmennamen und Aktenzeichen stehen lassen wollen. Eine solche Liste ist die bequemste Art, die
  eigene Leckrate zu ruinieren, und zwar unsichtbar: ein zu weites Muster schaltet die Erkennung
  faktisch ab, ohne dass irgendein Test rot wird. Ihre Lösung ist genau unser Kanarienprinzip, nur
  auf die Konfiguration angewandt. Das Zeitlimit je Muster ist zugleich ein Schutz gegen
  Ausdrücke, die den Dienst lahmlegen.
- **Phase**: 8 (Erkennung), zusammen mit der Erlaubnisliste selbst. Der Beispieltext mit den
  gepflanzten Werten gehört zum Leck-Zoo aus Phase 4 und muss nicht neu erfunden werden.

### A-04: Gemessene Regeln zu Fehlalarmen und Verdeckung

- **Herkunft**: README, Abschnitte zu `contains_pii`, `TEXT_ANONYMIZER_IGNORED_ENTITY_TYPES` und zur
  Sprache einer Datei.
- **Was dort gemessen ist, und was es uns spart**:
  - Datumsangaben und Adressen von Webseiten taugen nicht als Alarmgrund, weil sie in gewöhnlichen
    Sätzen vorkommen. Unser Spike kannte dasselbe Problem bei Telefonnummern gegen Fristdaten.
  - Eine Fundstelle **innerhalb** einer Webadresse zählt nur, wenn sie höher bewertet ist als die
    Adresse selbst. Mit den Zahlen: eine Telefonnummer darin bewertet 0,40 gegen 0,60 der Adresse und
    fällt deshalb heraus, eine Mailadresse, eine IBAN oder eine Kartennummer darin nicht. Wer
    Webadressen als Art ignoriert, bekommt die Funde darin wieder.
  - Eine Datei wird in der Sprache ihres Textes untersucht, aber die Kennzeichen der jeweils anderen
    Sprache werden trotzdem ersetzt, etwa eine deutsche Passnummer in einem englischen Brief.
- **Warum es bei uns zählt**: Das sind drei Entscheidungen, die wir in Phase 8 ohnehin treffen
  müssen, hier mit Zahlen statt mit Bauchgefühl. Die Verdeckungsregel kennt unser Entwurf bisher gar
  nicht: bei uns würde eine IBAN in einem Link heute vermutlich durchrutschen.
- **Phase**: 8 (Erkennung). Gegenprobe über den eigenen Leck-Zoo, nicht über ihre Beispiele.

### A-05: Eine geschwärzte Kopie wird nie erneut geschwärzt

- **Herkunft**: README, Abschnitt zur Dateiaktion.
- **Was es tut**: Eine Kopie wird nicht noch einmal bearbeitet. Hat sich das Original seit der Kopie
  geändert, entsteht eine neue Kopie neben der älteren, und die alte bleibt, bis jemand sie löscht.
  Ordneraktionen überspringen Dateien, für deren aktuellen Inhalt schon eine Kopie da ist.
- **Warum es bei uns zählt**: Unsere Ablage legt die Kopie neben das Original. Ohne diese Regel wird
  irgendwann eine Kopie der Kopie geschwärzt, und der Zähler im Dateinamen wächst still mit.
  Schlimmer: bei der Pseudonymisierung würde eine zweite Runde die Pseudonyme selbst wieder ersetzen.
- **Phase**: 10 (Freigabe und Ablage), klein, aber eine Regel mit eigenem Test.

### A-06: Die Zuordnungsdatei der Pseudonymisierung ist so geheim wie das Original

- **Herkunft**: README, Abschnitt zur Pseudonymisierung.
- **Was es tut**: Die Zuordnung von Platzhalter zu echtem Wert liegt als eigene Datei neben der
  Kopie, mit dem ausdrücklichen Hinweis, sie so vertraulich zu halten wie das Original und sie nicht
  zusammen mit der Kopie weiterzugeben.
- **Warum es bei uns zählt**: Phase 13 baut die Pseudonymisierung. Eine Zuordnungsdatei neben der
  herausgabefähigen Kopie ist die wahrscheinlichste Art, wie bei uns ein Leck entsteht, das keine
  Prüfschicht findet, weil die Datei gar nicht geprüft wird. Für uns heißt das: die Zuordnung gehört
  nicht neben die Kopie, sondern an einen Ort mit eigener Berechtigung, und der Ort braucht einen
  Owner-Entscheid.
- **Phase**: 13 (Pseudonymisierung), mit Owner-Frage zum Ablageort.

### Bewusst NICHT übernommen

- Die TaskProcessing-Aufgaben und die Assistant-Anbindung: sinnvoll für Klartext in einem Prompt,
  nicht für unseren Weg, der an Positionen in einem Dokument hängt. Wäre allenfalls ein eigenes
  Vorhaben nach v1.
- Die Grenze von 10 MiB je Datei: unsere Grenzen sind gemessen und stehen in den Jail-Profilen.
