---
phase: 03-positionsindex-und-dokumentmodell
plan: 03
status: checkpoint
subsystem: texte
tags: [texte, l10n, freigabe, hinweise, checkpoint]
requires:
  - "03-02: HintType mit 26 Wörtern (backend/src/pii_redaction_backend/index/model.py, d1c5c8b)"
provides:
  - ".planning/phases/03-positionsindex-und-dokumentmodell/03-TEXTS.md: Entwurf aller neuen Texte der Phase 3 in EN, DE, de_DE, FR (6 Gruppen) mit Owner-Fragen F1 bis F3; Freigabe offen"
affects: [03-09, 03-10, 03-12, 03-16]
tech-stack:
  added: []
  patterns:
    - "02-TEXTS-Muster: Tabelle Schlüssel | EN (Quelltext) | DE | de_DE | FR, bestehende Schlüssel als (besteht, geprüft) markiert"
    - "Inhaltsfreie Hinweistexte: einzige Platzhalter sind Zahlen (T-03-05)"
key-files:
  created:
    - .planning/phases/03-positionsindex-und-dokumentmodell/03-TEXTS.md
  modified: []
decisions:
  - "Zähler der Stufe reading_images zählt Seiten mit Bildern (eigener Schlüssel '%1$s of %2$s pages with images'), weil die OCR je Seite läuft und 03-13 len(ocrPages) meldet"
  - "Knopf zurück heißt 'Back to page 1' nach der Festlegung in 03-10, nicht 'zurück zur Übersicht'"
  - "index_failed: neuer Titel, Abhilfe und Benachrichtigung über bestehende freigegebene Schlüssel (job_failed)"
  - "Seitenbeschriftung: 'Page %1$s of %2$s', 'Page %s', 'Page %s cannot be loaded' ersetzen die drei 'Page 1'-Schlüssel"
metrics:
  duration: 25 min
  completed: 2026-12-16
  tasks: 1 von 2 (Task 2 ist der Freigabe-Checkpoint)
  files: 1
---

# Phase 3 Plan 03: Textentwurf der Phase 3 Summary (Checkpoint)

Entwurf aller neuen nutzersichtbaren Texte der Phase 3 in `03-TEXTS.md`: Sammelbereich "Nicht sichtbare Inhalte", Kenntnisnahme-Haken mit Sperre und Fehlerkarten, 26 inhaltsfreie Hinweistypen, Stufen `indexing`/`reading_images`, Fehlergrund `index_failed` und Seitenbeschriftung "Seite n von m"; DE/de_DE/EN/FR im Gleichstand, regelgeprüft. **Status: Checkpoint, Owner-Freigabe und Antworten auf F1 bis F3 stehen aus.** Der Abschnitt "Freigabe" in 03-TEXTS.md ist leer.

## Erledigt

| Task | Name | Commit | Dateien |
|---|---|---|---|
| 1 | Textentwurf 03-TEXTS.md | 6590f0c | .planning/phases/03-positionsindex-und-dokumentmodell/03-TEXTS.md |
| 2 | Freigabe der Texte und Antworten auf F1 bis F3 | offen (checkpoint:decision) | 03-TEXTS.md, Abschnitt "Freigabe" |

## Prüfung des Entwurfs

- Skript im Scratchpad (nicht im Repo), gelesen aus der Datei: 53 Tabellenzeilen in den Gruppen 1 bis 6, jede mit vier gefüllten Sprachspalten, de gleich de_DE, jeder Platzhalter des EN-Satzes auch in DE und FR, FR ohne `: ; ? !` ohne U+00A0, kein Pronomen-Bindestrich ohne U+2011.
- Gruppe 3: genau 26 Zeilen, Reihenfolge identisch mit den Werten von `HintType` in `index/model.py` (aus der Datei gelesen, nicht abgetippt).
- `grep -cP "\x{2013}|\x{2014}"` mit UTF-8-Locale: 0. Plan-Verify (`grep -c "invisible_text\|offpage_text\|index_failed\|reading_images"`): 12.
- ASCII-Umlaut-Prüfung über Wortliste: ein Treffer "Nachverfolgte" ist ein Fehlalarm (nach + verfolgt, kein ue-Ersatz), sonst keiner.
- Positivkontrolle: eine verfälschte Kopie mit Gedankenstrich, "fuer" und "ici ?" ohne U+00A0 löst alle drei Meldungen aus.

## Owner-Vorlage (Task 2, checkpoint:decision)

Texte gruppenweise in `03-TEXTS.md` (Deutsch zuerst):

1. Sammelbereich: Überschrift "Nicht sichtbare Inhalte", Einleitung "Das Dokument enthält Inhalte, die das Seitenbild nicht zeigt. Aufgeführt sind nur Art und Lage, nie der Inhalt selbst.", "Seite %s" / "Ohne Seitenlage", "%n Fundstelle(n)", Knöpfe "Zur Fundstelle" und "Zurück zu Seite 1", Markierung "Markierte Fundstelle des Hinweises".
2. Kenntnisnahme: Haken "Nicht sichtbare Inhalte zur Kenntnis genommen", gesperrter Knopf "Zuerst die nicht sichtbaren Inhalte zur Kenntnis nehmen.", Ablehnung "Kopie nicht angelegt" + "Die nicht sichtbaren Inhalte sind noch nicht zur Kenntnis genommen. Den Haken setzen und die Kopie erneut anlegen.", Speicherfehler "Die Kenntnisnahme ließ sich nicht speichern. Erneut versuchen."
3. 26 Hinweistypen, je nur die Art (z. B. "Text außerhalb des Seitenbereichs", "Weißer Text auf weißem Grund", "Dokumenteigenschaften wie Autor oder Firma", "Aus Bildern gelesener Text").
4. Fortschritt: "Dokument wird gelesen" / "Text und Positionen werden erfasst, auch nicht sichtbare Inhalte."; "Text in Bildern wird gelesen" / "Seiten mit Bildern dauern länger." mit Zähler "%1$s von %2$s Seiten mit Bildern".
5. `index_failed`: "Das Dokument ließ sich nicht vollständig lesen" + bestehender Satz "Die Datei neu analysieren. Bleibt der Fehler, die Verwaltung informieren."; Benachrichtigung über den bestehenden Text "Eine Analyse ist fehlgeschlagen".
6. Seitenbeschriftung: "Seite %1$s von %2$s", "Seite %s", "Seite %s ist gerade nicht abrufbar".

Fragen:

- **F1 Schwelle winziger Text (`tiny_text`, Annahme A9):** Vorschlag **1 pt**. Unter 1 pt ist Text im Seitenbild nicht als Schrift erkennbar; Kleingedrucktes (5 bis 8 pt) löst nichts aus. Ein höherer Wert fängt mehr, meldet aber Beschriftungen in Plänen. Bestätigen oder Wert nennen (Plan 03-09 setzt dann `TINY_PT`).
- **F2 Bildtext als Hinweis mit Kenntnisnahme-Pflicht (`image_text_ocr`):** Vorschlag **ja**. OCR-Zeichenboxen sind Schätzungen, der Prüfer soll Bildtext bewusst ansehen (Leckrate 0). Gegenargument: fast jede Datei mit Logo, Stempel oder Unterschrift bekommt die Pflicht. Bei "nein" bleibt das Wort in der Liste, 03-12 erzeugt keinen Hinweis; `image_text_unread` und `ocr_low_resolution` bleiben Hinweise.
- **F3 Überschrift und Umfang des Sammelbereichs:** Vorschlag **"Nicht sichtbare Inhalte"** (Owner-Wortlaut D-03-01). Zu bestätigen: (a) Bildtext und Metadaten stehen unter dieser Überschrift; (b) **Office-Hinweise haben meist keinen Sprungknopf**: bei DOCX/ODT stehen verborgener Text, Kommentare, Änderungen, Feldfunktionen, unbenutzte Kopf-/Fußzeilen und Dokumenteigenschaften nur im XML und erscheinen im Vorschau-PDF nicht. Sie zeigen "Ohne Seitenlage" und keinen Knopf "Zur Fundstelle"; die Zuordnung zum Vorschau-PDF legt erst Phase 7 fest. Springen können nur Hinweise, die das Vorschau-PDF zeigt (weißer Text, verdeckter Text, Bildtext). Bestätigen, dass D-03-01 so erfüllt ist.

Ohne Einwand gebaut: Zähler zählt Seiten mit Bildern; Knopf zurück heißt "Zurück zu Seite 1"; `index_failed` nutzt bestehende Abhilfe und Benachrichtigung.

Resume-Signal: "freigegeben" mit F1/F2/F3 oder die Liste der Änderungen. Die Fortsetzung arbeitet die Antworten wörtlich in den Abschnitt "Freigabe" von 03-TEXTS.md ein (Datum, Owner-Wortlaut, drei Antworten), ohne weitere Umformulierungen.

## Deviations from Plan

None - Task 1 wie geschrieben ausgeführt. Ein Hinweis für Plan 03-10 steht in Gruppe 1 von 03-TEXTS.md (kein Text, keine Abweichung): die Sicht liefert höchstens 200 Hinweise; die Liste darf bei mehr nicht stumm abschneiden, sonst braucht es einen eigenen Satz mit Nachfreigabe.

## Threat Flags

Keine neue Fläche. T-03-05 ist im Entwurf mitigiert: Regel im Kopf von 03-TEXTS.md, alle Platzhalter sind Zahlen (Prüfskript vergleicht Platzhalter je Zeile), kein Hinweistext nennt Inhalt, Autor, Teilname oder Dateiname.

## Known Stubs

Abschnitt "Freigabe" in 03-TEXTS.md ist bewusst leer, bis der Owner antwortet (Task 2).

## Self-Check: PASSED

- FOUND: .planning/phases/03-positionsindex-und-dokumentmodell/03-TEXTS.md
- FOUND: 6590f0c
