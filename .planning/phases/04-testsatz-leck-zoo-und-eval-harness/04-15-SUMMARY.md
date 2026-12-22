---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 15
subsystem: testing
tags: [leak-zoo, acrobat, schwaerzung, revisionen, annotationen, handrunde, befunde]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-02: ci/zoo/classes.json mit den Eintraegen pdf_acrobat_sanitize und pdf_acrobat_incremental, ci/zoo/check_manifest.py; 04-07: ci/zoo/proof.py mit pdf_raw_stream, pdf_text_two, pdf_revisions und first_revision; 04-11: die gemeinsame Ablage ci/zoo/files/ und das Muster der Stufe B"
provides:
  - "ci/zoo/files/pdf_acrobat_sanitize.pdf: Z19, Schwaerzungsmarkierung gesetzt und nicht angewendet, 8099 Byte"
  - "ci/zoo/files/acrobat_sanitized.pdf: die Gegenkontrolle derselben Sitzung, nach Anwenden und Bereinigen, 4221 Byte"
  - "ci/zoo/files/pdf_acrobat_incremental.pdf: Z20, inkrementell gespeichert, erste Revision traegt den alten Stand, 352259 Byte"
  - "ci/zoo/manifest.acrobat.json: beide Eintraege mit sha256, Byte-Zahl und Herkunft"
  - "ci/zoo/build_acrobat_base.py: Erzeuger der Ausgangsdateien aus rohen PDF-Bytes, ohne jede Bibliothek"
  - "backend/tests/test_zoo_acrobat_base.py: 25 Faelle ueber den Erzeuger, fuenf Mutationen gegengefahren"
  - "Drei Befunde fuer Phase 5: Annotationen tragen den Bearbeiternamen, Z20 entsteht erst ab einer Dateigroesse, Acrobats Warnung ist abschaltbar"
affects: [04-21, 04-22, 05]

# Actuals
actuals:
  tasks: 3
  commits: 1
plan_head_before: 51e2bbafdfb0f7b1a6335f3bdbd4c0d91a4b89fe

# Tech tracking
tech-stack:
  added: []
  notes: "Adobe Acrobat Pro 26.003.22210, Probe-Abo bis 29.12.2026, nur fuer diese Handrunde"
---

# 04-15: die zwei Leckklassen, die Acrobat schreibt

## Was entstanden ist

Die Handrunde ist am 22.12.2026 gelaufen, nachdem der Owner Acrobat Pro beschafft hat.
Beide Klassen liegen eingefroren im Baum, das Vollstaendigkeitstor ueberspringt keinen
Fall mehr, und `backend/tests/test_zoo_acrobat.py` geht mit 28 Faellen durch.

| Datei | Byte | Revisionen | Kanaele |
|---|---|---|---|
| `pdf_acrobat_sanitize.pdf` | 8099 | 2 | `pdf_raw_stream` und `pdf_text_two` finden den Wert |
| `acrobat_sanitized.pdf` | 4221 | 2 | keiner findet etwas |
| `pdf_acrobat_incremental.pdf` | 352259 | 2 | `pdf_revisions` findet den Wert in der ersten Revision (347808 Byte), `pdf_raw_stream` ebenfalls |

## Was anders lief als geplant

**Die Ausgangsdatei kommt aus keinem Buero-Programm.** Das Rezept nannte Word oder
LibreOffice. Gemessen geht beides nicht: LibreOffice schreibt den Flaechentext als
Glyphennummern einer Schriftteilmenge, mit Carlito wie mit auf Helvetica umgestellter
Schrift, und eine Rohsuche erreicht einen Marker darin nie. Die zwei vorhandenen
Word-PDF im Baum bestehen `pdf_raw_stream` nur, weil ihre Marker in einer Ueberschrift,
einem Zielnamen und einem Alternativtext stehen, also literal im Objektbereich. Beide
Acrobat-Klassen verlangen den Kanal aber auf gezeichneten Text.

Der Owner hat am 22.12.2026 den sorgfaeltigen Weg gewaehlt: rohe PDF-Bytes mit einer
der vierzehn Standardschriften, referenziert statt eingebettet, ohne jede Bibliothek.
Eine Ausgangsdatei aus PyMuPDF waere billiger gewesen, traegt aber das Muster der
Umsetzung in die Gegenprobe. Verworfen wurde auch, den Rohstromkanal aus der
geschlossenen Klassentabelle zu streichen.

**Die Grenze dieser Loesung, benannt statt verschwiegen:** Eine referenzierte
Standardschrift ist selbst untypisch. Echte Behoerdenexporte betten ein, und deshalb
findet eine Rohsuche in ihnen keinen gezeichneten Text. Z19 ist damit nur an einer
Datei belegbar, die in diesem einen Punkt unueblich ist. Der Pruefer der Phase 5 darf
sich auf den Rohstromkanal bei gezeichnetem Text nicht verlassen.

## Drei Befunde, die keiner vorher kannte

**1. Acrobat schreibt den Bearbeiternamen in jede Annotation.** Die erste Fassung von
Z19 trug `/T(Khaled Cherif)` in der Redaktionsannotation, den Klarnamen des Owners, in
einer Datei, die in ein oeffentliches Repository gehen sollte. Die Voreinstellung unter
Identitaet half nicht: Acrobat nimmt den Namen aus dem angemeldeten Konto, und eine
geaenderte Einstellung wirkt ohnehin nur auf neue Anmerkungen. Geaendert wurde er an
der Annotation selbst. Beide eingefrorenen Dateien tragen jetzt ausschliesslich
`Sachbearbeitung Fachbereich 3`, ueber alle Revisionen geprueft.

Fuer eine Behoerde heisst das: Wer eine Datei mit Markierungen oder Kommentaren
herausgibt, verraet, wer sie bearbeitet hat, auch wenn der Inhalt sauber ist. Der
Pruefer der Phase 5 muss Annotationsfelder als eigene Quelle personenbezogener Daten
behandeln, nicht nur Seitentext, Metadaten und Altrevisionen.

**2. Z20 entsteht erst ab einer gewissen Dateigroesse.** Acrobat waehlt zwischen
vollstaendigem Neuschrieb und Anhaengen nach der Groesse:

| Datei beim Speichern mit Strg+S | Ergebnis |
|---|---|
| 6136 Byte | vollstaendig neu geschrieben, 1 Revision |
| 347130 Byte | angehaengt, 2 Revisionen, erste ist das komplette Original |

Der Lauf mit 6 KB wurde mit abgeschalteter Option "Speichern unter optimiert fuer
schnelle Webanzeige" wiederholt und kam genauso heraus. Die Schwelle selbst ist nicht
gemessen; sie einzugrenzen kostete je Versuch eine Handrunde. Die Ausgangsdatei von Z20
traegt deshalb 122 Seiten.

Das ist der wichtigste Befund der Runde. Ein Testkorpus aus kleinen Dateien haette ein
Acrobat gezeigt, das harmlos aussieht, und die bekannteste Behoerden-Leckklasse
ueberhaupt waere nie aufgetreten.

**3. Acrobats Warnung ist abschaltbar.** Beim Ueberdecken mit einem schwarzen Rechteck
warnt Acrobat, dass ein Balken den Inhalt nicht loescht, mit einem Haken "Nicht mehr
anzeigen". In den Voreinstellungen steht zudem "Ueberlappende Inhalte beim Bereinigen
eines Dokuments nicht entfernen". Ein Hinweis, den man wegklicken kann, ist keine
Zusicherung; unsere App misst nach.

## Zwei Tore, die eine benannte Ausnahme bekommen haben

Die Z20-Datei ist 352259 Byte gross und damit ueber der Grenze von 200 kB je Datei. Die
Groesse ist die Bedingung der Klasse, nicht Nachlaessigkeit, und kleiner geht nicht ohne
eine weitere Handrunde gegen eine ungemessene Schwelle. Owner-Freigabe am 22.12.2026.
Beide Tore, `test_ci_corpus_budget.py` und `test_zoo_stage_b.py`, nennen genau diese
eine Datei mit einer eigenen Obergrenze, wiegen sie weiterhin, und je ein neuer Test
haelt fest, dass die Ausnahme benannt bleibt, wirklich gebraucht wird, fuer niemanden
sonst gilt und ueber ihrer eigenen Decke wieder rot wird. Der Gesamtbestand liegt mit
624 kB unveraendert unter 2 MB.

## Stand der Tore

Vollsuite 4160 passed, 286 skipped, 0 failed. ruff, ruff format, pyright und vulture
gruen. `check_manifest.py --strict` meldet 26 Eintraege, 0 Befunde, 3 offene Klassen:
`pdf_signature` (Z05), `pdf_incremental` (P2) und `docx_cropped_image` (Z07).

## Was als Naechstes moeglich waere

Z05 und P2 warten seit dem 17.12. auf ein Signierwerkzeug. Eine digitale Unterschrift
haengt laut PDF-Format zwingend eine Revision an, eine mit Acrobat signierte Datei waere
also beide Klassen auf einmal. Das Probe-Abo laeuft bis zum 29.12.2026. Entscheid beim
Owner.
