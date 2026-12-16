# Phase 3: Texte zur Freigabe (D-03-01, Muster D-02-03)

Entwurf vom 2026-12-16. Alle neuen nutzersichtbaren Texte der Phase 3, Deutsch zuerst gedacht, Schlüssel = englischer Quelltext in `t('pii_redaction', ...)` bzw. `n('pii_redaction', ...)`. Plan 03-10 trägt jeden freigegebenen Satz wortgleich in die acht Katalogdateien ein (`php/l10n/{de,de_DE,en,fr}.{json,js}`), Plan 03-16 prüft sie auf den Playwright-Bildern.

Regeln für den Entwurf (aus 02-TEXTS.md unverändert übernommen):

- Titel kurz ohne Punkt, darunter ein Abhilfe-Satz (D-02-01). Deutsch unpersönlich im Infinitiv, Französisch mit "vous" im Imperativ.
- `de` und `de_DE` sind wortgleich (Owner-Freigabe 2026-11-16, Rückfrage 1); die Spalte de_DE ist daher gleich DE.
- Französisch: U+00A0 vor `: ; ? !`; U+2011 an jedem Bindestrich zwischen Verb und Pronomen und vor -ci/-là (Owner 29.11.2026). Die neuen französischen Sätze sind so gebaut, dass beides nicht nötig ist; Apostroph ASCII wie im übrigen Katalog.
- Keine Statuscodes, keine Kürzel wie XMP, OCR, PDF/A, keine Gedankenstriche, keine Emojis, echte Umlaute.
- **Inhaltsfrei (T-03-05, Muster T-02-33):** Ein Hinweistext nennt nur die Art, die Seite und die Anzahl. Nie Inhalt, Autor, Firma, Teilname, Dateiname oder Pfad. Die einzigen Platzhalter in dieser Datei sind Zahlen (`%s`, `%1$s`, `%2$s`, `%n`); jede Zahl stammt aus `page`, `count`, `pagesDone` oder `pagesTotal`, nie aus Dokumenttext.

Bestehende Schlüssel, die die Phase wiederverwendet, sind mit "(besteht, geprüft)" markiert; sie bleiben im Wortlaut unverändert und werden hier nur der Vollständigkeit halber gezeigt.

## Gruppe 1: Sammelbereich "Nicht sichtbare Inhalte" (D-03-01)

Der Bereich erscheint auf der Prüfseite nur, wenn der Auftrag mindestens einen Hinweis hat. Je Hinweis eine Zeile: Art (Gruppe 3), Lage ("Seite n" oder "Ohne Seitenlage"), Anzahl, und nur bei Hinweisen mit Fläche auf einer Seite der Knopf "Zur Fundstelle".

| Ort / Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Überschrift (h3) | Not visible content | Nicht sichtbare Inhalte | Nicht sichtbare Inhalte | Contenus non visibles |
| Einleitung | The document contains content that the page image does not show. Only its kind and position are listed, never the content itself. | Das Dokument enthält Inhalte, die das Seitenbild nicht zeigt. Aufgeführt sind nur Art und Lage, nie der Inhalt selbst. | Das Dokument enthält Inhalte, die das Seitenbild nicht zeigt. Aufgeführt sind nur Art und Lage, nie der Inhalt selbst. | Le document contient des éléments que l'image de la page n'affiche pas. Seuls leur type et leur emplacement sont indiqués, jamais leur contenu. |
| Lage mit Seite | Page %s | Seite %s | Seite %s | Page %s |
| Lage ohne Seite | No page position | Ohne Seitenlage | Ohne Seitenlage | Sans position sur la page |
| Anzahl, Einzahl (`n()`) | %n occurrence | %n Fundstelle | %n Fundstelle | %n occurrence |
| Anzahl, Mehrzahl (`n()`) | %n occurrences | %n Fundstellen | %n Fundstellen | %n occurrences |
| Knopf Sprung | Show location | Zur Fundstelle | Zur Fundstelle | Voir l'emplacement |
| Knopf zurück | Back to page 1 | Zurück zu Seite 1 | Zurück zu Seite 1 | Retour à la page 1 |
| Markierung auf dem Seitenbild (`aria-label`) | Marked location of the hint | Markierte Fundstelle des Hinweises | Markierte Fundstelle des Hinweises | Emplacement signalé de l'indication |

Hinweise:

- Katalogform der Anzahl wie die bestehenden `n()`-Einträge: Schlüssel `_%n occurrence_::_%n occurrences_`, FR mit zwei Formen (Einzahl für 0 und 1 nach der französischen Pluralregel).
- "Lage mit Seite" ist ein eigener kurzer Schlüssel `Page %s` und wird auch in Gruppe 6 genutzt, wenn die Seitenzahl insgesamt unbekannt ist.
- Knopf zurück: Der Kontext von Plan 03-03 nennt "zurück zur Übersicht", Plan 03-10 legt fest "Knopf zurück zu Seite 1" (die Übersicht steht ohnehin unter dem Bild, angezeigt wird nach dem Sprung eine andere Seite). Der Entwurf folgt 03-10; die Übersicht bleibt sichtbar, der Knopf stellt das Seitenbild zurück.
- Die Markierung trägt einen festen Satz ohne Art und ohne Seite, damit der Bildschirmleser nichts vorliest, was nicht schon in der Zeile steht.
- Beobachtung für Plan 03-10 (kein Text): Die Sicht liefert höchstens 200 Hinweise. Werden es mehr, darf die Liste nicht stumm abschneiden (Leckrate-0-Regel). Hinweise sind je Art und Seite zusammengefasst, 200 Zeilen sind daher kaum erreichbar; tritt der Fall doch ein, braucht er einen eigenen Satz und damit eine Nachfreigabe.

## Gruppe 2: Kenntnisnahme (D-03-01)

Der Haken steht unter der Liste des Sammelbereichs. Ohne Haken bleibt "Platzhalter-Kopie anlegen" gesperrt, der Server lehnt die Anlage zusätzlich ab (Plan 03-10). Die Pflicht gilt nur, wenn Hinweise existieren.

| Ort / Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Haken | Not visible content reviewed | Nicht sichtbare Inhalte zur Kenntnis genommen | Nicht sichtbare Inhalte zur Kenntnis genommen | Contenus non visibles examinés |
| Hinweis am gesperrten Knopf | Review the content that is not visible first. | Zuerst die nicht sichtbaren Inhalte zur Kenntnis nehmen. | Zuerst die nicht sichtbaren Inhalte zur Kenntnis nehmen. | Examinez d'abord les contenus non visibles. |
| Fehlerkarte Ablehnung T (besteht, geprüft) | Copy not created | Kopie nicht angelegt | Kopie nicht angelegt | Copie non créée |
| Fehlerkarte Ablehnung A | The content that is not visible has not been reviewed yet. Tick the box and create the copy again. | Die nicht sichtbaren Inhalte sind noch nicht zur Kenntnis genommen. Den Haken setzen und die Kopie erneut anlegen. | Die nicht sichtbaren Inhalte sind noch nicht zur Kenntnis genommen. Den Haken setzen und die Kopie erneut anlegen. | Les contenus non visibles n'ont pas encore été examinés. Cochez la case et relancez la création de la copie. |
| Fehlerhinweis Haken nicht gespeichert | The confirmation could not be saved. Try again. | Die Kenntnisnahme ließ sich nicht speichern. Erneut versuchen. | Die Kenntnisnahme ließ sich nicht speichern. Erneut versuchen. | La confirmation n'a pas pu être enregistrée. Réessayez. |

Hinweise:

- Die Ablehnung entsteht in zwei Fällen: der Haken fehlt, oder er stammt aus einer früheren Analyse und die Hinweisliste ist neu (Plan 03-10, `hintsAcknowledged` vergleicht die Zeitpunkte). Der Satz "noch nicht zur Kenntnis genommen" deckt beide Fälle ab, ohne den technischen Grund zu nennen.
- Der Titel der Fehlerkarte ist der bestehende Titel "Copy not created" (Phase 2, Ordner ohne Schreibrecht); nur der Abhilfe-Satz ist neu.
- Der Fehlerhinweis folgt dem freigegebenen Muster der Signatur-Bestätigung ("The answer could not be saved. Try again.").
- Der Haken ist kein Bekenntnis in der Ich-Form, sondern eine Feststellung im Partizip, damit Deutsch unpersönlich bleibt (Rückfrage 1 aus 02-TEXTS.md).

## Gruppe 3: Hinweistypen (geschlossene Liste `HintType`, 26 Wörter)

Reihenfolge wie `backend/src/pii_redaction_backend/index/model.py` (Plan 03-02, d1c5c8b). Jede Zeile nennt nur die Art.

| Wort | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `offpage_text` | Text outside the page area | Text außerhalb des Seitenbereichs | Text außerhalb des Seitenbereichs | Texte hors de la zone de la page |
| `invisible_text` | Invisible text | Unsichtbarer Text | Unsichtbarer Text | Texte invisible |
| `transparent_text` | Transparent text | Transparenter Text | Transparenter Text | Texte transparent |
| `white_text` | White text on a white background | Weißer Text auf weißem Grund | Weißer Text auf weißem Grund | Texte blanc sur fond blanc |
| `covered_text` | Text covered by other content | Von anderen Inhalten verdeckter Text | Von anderen Inhalten verdeckter Text | Texte recouvert par d'autres éléments |
| `tiny_text` | Text in tiny print | Text in winziger Schrift | Text in winziger Schrift | Texte en caractères minuscules |
| `hidden_layer` | Text on a hidden layer | Text auf einer ausgeblendeten Ebene | Text auf einer ausgeblendeten Ebene | Texte sur un calque masqué |
| `actualtext_differs` | Stored text differs from the displayed text | Hinterlegter Text weicht vom angezeigten ab | Hinterlegter Text weicht vom angezeigten ab | Le texte enregistré diffère du texte affiché |
| `annotation_text` | Text in annotations | Text in Anmerkungen | Text in Anmerkungen | Texte dans des annotations |
| `form_field` | Content of form fields | Inhalte von Formularfeldern | Inhalte von Formularfeldern | Contenu de champs de formulaire |
| `attachment` | Attached files | Angehängte Dateien | Angehängte Dateien | Fichiers joints |
| `older_revision` | Earlier version of the document | Frühere Fassung des Dokuments | Frühere Fassung des Dokuments | Version antérieure du document |
| `bookmarks` | Bookmarks | Lesezeichen | Lesezeichen | Signets |
| `document_properties` | Document properties such as author or company | Dokumenteigenschaften wie Autor oder Firma | Dokumenteigenschaften wie Autor oder Firma | Propriétés du document comme l'auteur ou l'entreprise |
| `xmp_metadata` | Embedded metadata | Eingebettete Metadaten | Eingebettete Metadaten | Métadonnées intégrées |
| `hidden_text` | Text formatted as hidden | Als verborgen formatierter Text | Als verborgen formatierter Text | Texte mis en forme comme masqué |
| `unused_header_footer` | Unused header or footer | Nicht verwendete Kopf- oder Fußzeile | Nicht verwendete Kopf- oder Fußzeile | En-tête ou pied de page non utilisé |
| `comments` | Comments | Kommentare | Kommentare | Commentaires |
| `tracked_changes` | Tracked changes | Nachverfolgte Änderungen | Nachverfolgte Änderungen | Modifications suivies |
| `embedded_object` | Embedded objects | Eingebettete Objekte | Eingebettete Objekte | Objets incorporés |
| `alt_text` | Alternative text of images | Alternativtext von Bildern | Alternativtext von Bildern | Texte alternatif d'images |
| `field_code` | Field codes | Feldfunktionen | Feldfunktionen | Codes de champ |
| `hidden_part` | Document part that is not displayed | Nicht angezeigter Dokumentteil | Nicht angezeigter Dokumentteil | Partie du document non affichée |
| `image_text_ocr` | Text read from images | Aus Bildern gelesener Text | Aus Bildern gelesener Text | Texte lu dans des images |
| `image_text_unread` | Images whose text could not be read | Bilder, deren Text sich nicht lesen ließ | Bilder, deren Text sich nicht lesen ließ | Images dont le texte n'a pas pu être lu |
| `ocr_low_resolution` | Images with too low a resolution for reliable reading | Bilder mit zu geringer Auflösung für sicheres Lesen | Bilder mit zu geringer Auflösung für sicheres Lesen | Images d'une résolution trop faible pour une lecture fiable |

Hinweise:

- `document_properties` nennt "Autor oder Firma" als Beispiel der Art, nie den Wert. Der Wert steht weder in der Hinweiszeile noch in der Statusantwort (Hint trägt nur `type`, `page`, `rect`, `count`).
- `xmp_metadata` ohne das Kürzel XMP (Regel "keine Kürzel im Nutzertext"); "Eingebettete Metadaten" grenzt sich von den Dokumenteigenschaften ab.
- `field_code`: "Feldfunktionen" ist das Wort, das Word selbst im Deutschen verwendet; LibreOffice sagt "Feldbefehle". Der Entwurf folgt Word, weil DOCX der häufigere Fall ist.
- `unused_header_footer`: Bindestrich in "En-tête" und "Kopf- oder Fußzeile" ist eine Wortfuge, kein Pronomen-Bindestrich; U+2011 greift nicht.
- `image_text_ocr` und `ocr_low_resolution` vermeiden das Kürzel OCR. Ob `image_text_ocr` überhaupt als Hinweis erscheint, entscheidet F2.
- `older_revision` meint eine frühere Fassung, die in derselben PDF-Datei mitgespeichert ist (inkrementelle Speicherung); der Satz sagt bewusst nicht "Version", damit niemand an Nextcloud-Dateiversionen denkt.

## Gruppe 4: Fortschritt (Stufenzeilen `indexing` und `reading_images`, Plan 03-08/03-13)

| Ort / Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `indexing` Titel | Reading the document | Dokument wird gelesen | Dokument wird gelesen | Lecture du document |
| `indexing` Text | Text and positions are recorded, including content that is not visible. | Text und Positionen werden erfasst, auch nicht sichtbare Inhalte. | Text und Positionen werden erfasst, auch nicht sichtbare Inhalte. | Le texte et les positions sont relevés, y compris les contenus non visibles. |
| `reading_images` Titel | Reading text in images | Text in Bildern wird gelesen | Text in Bildern wird gelesen | Lecture du texte des images |
| `reading_images` Text | Pages with images take longer. | Seiten mit Bildern dauern länger. | Seiten mit Bildern dauern länger. | Les pages avec des images prennent plus de temps. |
| `reading_images` Zähler | %1$s of %2$s pages with images | %1$s von %2$s Seiten mit Bildern | %1$s von %2$s Seiten mit Bildern | %1$s sur %2$s pages avec des images |

Hinweise:

- Entscheid im Entwurf zum Zähler: gezählt werden **Seiten mit Bildern**, nicht Bilder. Das Backend meldet bei `reading_images` `pagesDone` von `pagesTotal` = Zahl der OCR-Kandidatenseiten (Plan 03-13: "Stage.READING_IMAGES mit 0 von len(ocrPages)"). Ein Zähler "Bild n von m" wäre unehrlich, weil eine Seite mehrere Bilder trägt und die OCR je Seite läuft. Der bestehende Zähler "%1$s of %2$s pages" (Phase 2, Seitenbilder) passt nicht, weil m hier nicht die Seitenzahl des Dokuments ist; daher ein eigener Schlüssel.
- `indexing` hat keinen Zähler (Plan 03-13: Stage.INDEXING ohne Zähler); die Stufe zeigt nur Titel und Text.
- Bilder in DOCX/ODT werden über das Vorschau-PDF gelesen (D-03-05); der Text "Seiten mit Bildern" gilt daher für alle drei Formate.

## Gruppe 5: Fehlergrund `index_failed` (Plan 03-08)

| Ort / Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| `index_failed` T | The document could not be read completely | Das Dokument ließ sich nicht vollständig lesen | Das Dokument ließ sich nicht vollständig lesen | Le document n'a pas pu être lu entièrement |
| `index_failed` A (besteht, geprüft) | Analyse the file again. If it persists, tell your administrators. | Die Datei neu analysieren. Bleibt der Fehler, die Verwaltung informieren. | Die Datei neu analysieren. Bleibt der Fehler, die Verwaltung informieren. | Relancez l'analyse. Si l'erreur persiste, prévenez l'administration. |
| Benachrichtigung Titel (besteht, geprüft) | An analysis failed | Eine Analyse ist fehlgeschlagen | Eine Analyse ist fehlgeschlagen | Une analyse a échoué |
| Benachrichtigung Text (besteht, geprüft) | The review page shows why. | Die Prüfseite zeigt den Grund. | Die Prüfseite zeigt den Grund. | La page de vérification indique pourquoi. |

Hinweise:

- `index_failed` entsteht erst nach dem Start der Analyse (das Index-Kind scheitert); wie `render_failed` löst er eine Benachrichtigung aus. Dafür gibt es keinen neuen Text: der Auftrag sendet `job_failed` mit den bestehenden, freigegebenen Sätzen (`php/lib/Notification/Notifier.php:54`).
- Abhilfe ist der bestehende Satz des allgemeinen Fehlers, weil der Nutzer die Ursache nicht kennt und ein Rat wie "als PDF speichern" bei einer PDF-Datei ins Leere ginge. Der Titel sagt, was geschah ("nicht vollständig lesen"), damit niemand eine Kopie erwartet, die Teile übergeht: es gibt dann keine Kopie.
- Die DE- und FR-Zeilen der bestehenden Schlüssel sind aus `php/l10n/de.json` und `php/l10n/fr.json` abgeschrieben; Plan 03-10 legt sie nicht neu an.

## Gruppe 6: Seitenbeschriftung über Seite 1 hinaus

Bisher zeigt die Prüfseite nur Seite 1 ("Page 1 of %s", "Page 1", "Page 1 cannot be loaded"). Mit dem Sprung zur Fundstelle zeigt sie jede Seite n.

| Ort / Zeile | EN (Quelltext) | DE | de_DE | FR |
|---|---|---|---|---|
| Beschriftung und `alt` des Seitenbilds | Page %1$s of %2$s | Seite %1$s von %2$s | Seite %1$s von %2$s | Page %1$s sur %2$s |
| Beschriftung, Seitenzahl unbekannt | Page %s | Seite %s | Seite %s | Page %s |
| Fehler Seitenbild T | Page %s cannot be loaded | Seite %s ist gerade nicht abrufbar | Seite %s ist gerade nicht abrufbar | La page %s n'est pas disponible |
| Fehler Seitenbild A (besteht, geprüft) | Load it again. If it persists, tell your administrators. | Erneut laden. Bleibt der Fehler, die Verwaltung informieren. | Erneut laden. Bleibt der Fehler, die Verwaltung informieren. | Rechargez‑la. Si l'erreur persiste, prévenez l'administration. |

Hinweise:

- "Page %1$s of %2$s" ersetzt "Page 1 of %s"; "Page %s" ersetzt "Page 1"; "Page %s cannot be loaded" ersetzt "Page 1 cannot be loaded". Die alten Schlüssel verschwinden aus Vue und Katalogen, sobald nichts sie mehr nutzt (Plan 03-10). Der Wortlaut der neuen Zeilen ist der alte mit der Zahl als Platzhalter; nur die Zahl wechselt.
- "Page 1 appears shortly." (Stufe `rendering`) bleibt unverändert: beim Erstellen der Bilder erscheint weiter zuerst Seite 1.
- Der Abhilfe-Satz "Rechargez‑la" trägt bereits U+2011 (Phase 2, Quick 261129-do6) und bleibt so.

## Owner-Fragen

**F1: Schwelle für `tiny_text` (Annahme A9).** Vorschlag: **1 pt**. Zeichen mit einer Schriftgröße unter 1 pt gelten als "Text in winziger Schrift" und erscheinen als Hinweis. Begründung: Unter 1 pt ist Text auf dem Seitenbild bei 100 % nicht als Schrift erkennbar, aber vollständig im Dokument enthalten; Fußnoten und Kleingedrucktes liegen bei 5 bis 8 pt und lösen keinen Hinweis aus. Ein höherer Wert (etwa 2 oder 3 pt) fängt mehr versteckten Text, meldet aber auch echte Linien-Beschriftungen in Plänen. Der Wert steht heute als `TINY_PT = 1.0` in `index/model.py`; Plan 03-09 übernimmt eine abweichende Antwort von hier. **Bitte: 1 pt bestätigen oder einen Wert nennen.**

**F2: Erscheint Bildtext (`image_text_ocr`) als Hinweis und löst er die Kenntnisnahme-Pflicht aus?** Vorschlag: **ja**. Begründung: Die Zeichenboxen der Bilderkennung sind Schätzungen; der Prüfer soll Text in Bildern bewusst ansehen, bevor eine Kopie entsteht (Leckrate-0-Regel). Gegenargument: Fast jede Datei mit Logo, Stempel oder eingescannter Unterschrift bekommt damit die Pflicht zum Haken. Bei "nein" bleibt das Wort in der Liste (Gleichstand Python, PHP, Katalog), Plan 03-12 erzeugt dafür aber keinen Hinweis; `image_text_unread` und `ocr_low_resolution` bleiben in beiden Fällen Hinweise. **Bitte: ja oder nein.**

**F3: Überschrift und Umfang des Sammelbereichs.** Vorschlag: **"Nicht sichtbare Inhalte"** (EN "Not visible content", FR "Contenus non visibles"), Owner-Wortlaut aus D-03-01. Zu bestätigen sind zwei Punkte:

1. Unter dieser Überschrift stehen auch Bildtext und Metadaten (Dokumenteigenschaften, Kommentare, Änderungen, Anhänge), obwohl Bildtext auf dem Seitenbild durchaus sichtbar ist, nur nicht als Text. Eine Alternative wäre "Nicht angezeigte Inhalte" oder "Verborgene Inhalte"; der Entwurf bleibt beim Owner-Wortlaut.
2. **Office-Hinweise haben meist keinen Sprungknopf.** Bei DOCX und ODT stehen verborgener Text, Kommentare, nachverfolgte Änderungen, Feldfunktionen, nicht verwendete Kopf- und Fußzeilen und Dokumenteigenschaften nur im XML der Datei und erscheinen im Vorschau-PDF nicht. Diese Hinweise zeigen "Ohne Seitenlage" und **keinen Knopf "Zur Fundstelle"**. Die Zuordnung eines Office-Funds zu einer Stelle im Vorschau-PDF legt erst Phase 7 fest (CONTEXT, Deferred). Springen können nur Hinweise, die das Vorschau-PDF selbst zeigt, etwa weißer Text, verdeckter Text oder Bildtext. **Bitte bestätigen, dass D-03-01 ("je Hinweis mit Sprung zur Fundstelle") mit dieser Einschränkung erfüllt ist.**

Weitere Punkte im Entwurf, die ohne Einwand so gebaut werden:

- Zähler der Bildlesung zählt Seiten mit Bildern (Gruppe 4).
- Der Knopf zurück heißt "Zurück zu Seite 1" (Gruppe 1).
- `index_failed` hat einen neuen Titel und nutzt den bestehenden Abhilfe-Satz und die bestehende Benachrichtigung (Gruppe 5).

## Freigabe

Freigabe: erteilt am 2026-12-16

Vorlage: Task 2 von Plan 03-03. Der Owner hat alle sechs Gruppen vollständig gesehen und am 16.12.2026 geantwortet, im Wortlaut: "Ich gebe sie frei". Alle Texte gelten wie entworfen, in allen drei Sprachen, ohne Nachtextung. Antworten auf die drei Fragen:

1. **F1: 1 pt.** Der Vorschlag ist bestätigt; Zeichen unter 1 pt gelten als `tiny_text`. `TINY_PT` in `index/model.py` bleibt 1.0, Plan 03-09 ändert den Wert nicht.
2. **F2: ja.** `image_text_ocr` erscheint als Hinweis und löst die Kenntnisnahme-Pflicht aus; Plan 03-12 erzeugt den Hinweis.
3. **F3: bestätigt.** Überschrift "Nicht sichtbare Inhalte"; Bildtext und Metadaten stehen mit darunter. Office-Hinweise ohne Seitenlage zeigen "Ohne Seitenlage" und keinen Knopf "Zur Fundstelle"; D-03-01 gilt mit dieser Einschränkung als erfüllt, die Zuordnung zum Vorschau-PDF bleibt Phase 7.

Ebenfalls ohne Einwand mitfreigegeben sind die drei Festlegungen des Entwurfs: der Zähler der Bildlesung zählt Seiten mit Bildern (Gruppe 4), der Knopf zurück heißt "Zurück zu Seite 1" (Gruppe 1), `index_failed` hat nur einen neuen Titel und nutzt bestehende Abhilfe und Benachrichtigung (Gruppe 5).
