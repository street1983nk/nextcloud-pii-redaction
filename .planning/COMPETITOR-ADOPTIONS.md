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
