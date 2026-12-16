---
phase: 03-positionsindex-und-dokumentmodell
plan: 16
subsystem: ci-playwright, review-page
tags: [D-03-01, DOC-03, T-03-42, T-03-43, playwright, ui-acceptance, contract-gate]
requires:
  - phase: 03-10
    provides: Prüfseite mit Sammelbereich, Sprung mit Markierung, Haken, 409 hintsPending, Stufen indexing/reading_images, Karte index_failed, 45 Katalogsätze
  - phase: 03-13
    provides: Stufe reading_images mit Zähler Seiten mit Bildern, Stufe indexing ohne Zähler
  - phase: 02-39
    provides: Raster, forgeState/forgeStatus, translated(), Vertragstor mit Selbsttests
provides:
  - Raster-Zustände hinweise-liste, hinweise-sprung, hinweise-kenntnisnahme, hinweise-gesperrt-409, hinweise-alle-woerter, lauf-indexing, lauf-reading_images, fehlgeschlagen-index_failed
  - HINT_TYPES in helpers.ts (26 Wörter), Forged mit hints und hintsAcknowledged, Prüfung jedes gefälschten Hinweises
  - translatedPlural() für n()-Sätze, translated(..., { sameAsSource }) für freigegebene gleichlautende Einträge
  - screenshot() mit angepasstem Sichtfenster für die Prüfseite und Lageprüfung benannter Elemente
  - Vertragstor: Raster und Wortliste der Phase 3, HINT_LABELS gegen hintWords.ts und Kataloge, STAGE_TEXTS gegen die Vue
  - Prüfseite scrollt ab Nextcloud 33 in einem eigenen Bereich; Markierung zweifarbig mit mindestens 3:1
affects: [03-17, 03-18]
tech-stack:
  added: []
  patterns:
    - "Bildhelfer misst den Überlauf von #pii-review und vergrößert das Sichtfenster, statt sich auf fullPage zu verlassen (Owner-Lehre Abschnittsbild)"
    - "Gefälschtes Seitenbild ohne Inhalt, im Browser gezeichnet (neutralPng, forgePageImage)"
key-files:
  created: []
  modified:
    - ci/playwright/helpers.ts
    - ci/playwright/review.spec.ts
    - backend/tests/test_playwright_contract.py
    - php/css/review.css
key-decisions:
  - "Die fünf Hinweis-Zustände laufen als eigener Test neben der FORGED-Schleife, damit ein Fehler dort die übrigen Bilder nicht verdeckt; lauf-indexing, lauf-reading_images und index_failed stehen in der Schleife"
  - "index_failed sichert Titel und Abhilfe über REFUSAL_TEXTS (OWN_CARD_FAILURES im Tor), wie protection_broken"
  - "Seitenbild 1 bleibt im CI echt, nur Seite 2 ist das neutrale Bild des Sprungs (Plan); die Markierung wird gegen das Bild gemessen (rect/10000, 1 Prozent)"
  - "Markierung: Randfarbe des Fehlerzustands plus Umriss in der Seitengrundfarbe (flach, kein Schatten, nur Servervariablen); eine der beiden Tönungen erreicht auf heller Seite in jedem Thema 3:1"
requirements-completed: []
duration: ca. 55 min
completed: 2026-12-16
---

# Phase 3 Plan 16: Playwright-Raster und Vertragstor der Phase 3 Summary

**Acht neue Prüfseiten-Zustände in allen zwölf Projekten mit Katalogzusicherung je Satz und je Wort, Vertragstor mit Wortliste und Selbsttests; dabei zwei echte Produktfehler der Prüfseite unter Nextcloud 33 gefunden und behoben (Seite scrollte nicht, Markierung praktisch unsichtbar).**

## Leistung

- Dauer: ca. 55 min (davon rund 30 min lokale Playwright-Läufe)
- Abgeschlossen: 2026-12-16
- Tasks: 2 von 2, plus eine Fehlerbehebung (Regel 1)
- Geänderte Dateien: 4

## Task-Commits

| Task | Inhalt | Commit | Dateien |
|------|--------|--------|---------|
| Fix (Regel 1) | Prüfseite scrollt im eigenen Bereich, Markierung sichtbar | e34ec94 | php/css/review.css |
| 1 | Fälschungshelfer und neue Zustände | 853eba7 | ci/playwright/helpers.ts, ci/playwright/review.spec.ts |
| 2 | Vertragstor erweitert | 3467943 | backend/tests/test_playwright_contract.py |

## Was gebaut wurde

- **helpers.ts:** `HINT_TYPES` (26 Wörter in der Reihenfolge von `HintType`), `ForgedHint`, `Forged.hints` und `Forged.hintsAcknowledged` (Standard leer und false) in Anfangszustand und Statusantwort. `checkHints` lehnt jedes Wort außerhalb der Liste ab, ebenso jede Form, die `parseHints` in hintWords.ts still verwerfen würde (Seite, Rechteck 0..10000, Anzahl ab 1, Hinweise nur im Status review); sonst fehlte eine Zeile im Bild ohne Meldung. `translatedPlural()` liest die Pluralform des Katalogs nach seiner `pluralForm` (nur die zwei ausgelieferten Regeln, jede andere scheitert). `translated()` nimmt mit `sameAsSource` einen freigegebenen Eintrag an, der wie die Quelle lautet ("Page %s" im Französischen), der Schlüssel muss trotzdem im Katalog stehen. `neutralPng`, `forgePageImage`.
- **screenshot():** misst den Überlauf von `#pii-review`, vergrößert das Sichtfenster um genau diesen Betrag, prüft, dass jedes übergebene Element vollständig im Bild liegt, und stellt das Sichtfenster danach zurück.
- **review.spec.ts:** `lauf-indexing` (Titel und Text, kein Zähler), `lauf-reading_images` (Zähler "3 von 7 Seiten mit Bildern", nicht der Zähler der Seitenbilder), `fehlgeschlagen-index_failed` (eigene Karte über REFUSAL_TEXTS). Ein eigener Test mit `hinweise-liste` (sechs Hinweise: mit Seite und Fläche, Seite ohne Fläche, ohne Lage, drei Seiten; Haken offen, Kopie gesperrt mit Satz und aria-describedby), `hinweise-sprung` (Seite 2 als neutrales Bild, Beschriftung und alt "Seite 2 von 3", Fokus auf der Beschriftung, Markierung mit aria-label, Lage = rect/10000 auf 1 Prozent, Kontrast der Markierung mindestens 3:1 auf grauer und weißer Seite), `hinweise-kenntnisnahme` (gefälschtes 200 auf hints/seen, genau ein POST, Haken gesetzt und gesperrt, Kopie frei), `hinweise-gesperrt-409` (Haken aus früherer Liste, gefälschtes 409 hintsPending, Karte "Kopie nicht angelegt" mit Abhilfe der Gruppe 2, nicht die allgemeine Fehlerkarte, Haken wieder offen), `hinweise-alle-woerter` (26 Zeilen, jedes Wort einzeln gegen den Katalog). Gegenproben: ohne Hinweise kein Sammelbereich, kein Sperrsatz, Kopie frei; nach "Zurück zu Seite 1" keine Markierung, Seite 1, Fokus zurück auf dem Sprungknopf.
- **Vertragstor:** GRID um die sieben Einzelzustände, EXPANDED und OWN_CARD_FAILURES um index_failed; `hint_word_problems` (HINT_TYPES gleich `HintType` per Import, Prüfung im Fälscher, Felder in forgeState, HINT_LABELS gleich `hintLabel()` und in allen drei Katalogen, ALL_WORDS aus HINT_TYPES, die Schleife je Wort steht im Block vor dem Bild); `stage_text_problems` (STAGE_TEXTS gleich `line()` der Vue). Selbsttests mit gekürzter Liste, fehlendem und umformuliertem Etikett, fehlendem Katalogschlüssel, fehlender Schleife, fehlendem Bild, umformulierter Stufenzeile.

## Verifikation

- `npx tsc --noEmit -p tsconfig.json`: Exit 0. `npx playwright test --list`: 432 Tests in 4 Dateien.
- `uv run pytest -q tests/test_playwright_contract.py`: 31 passed; `test_ui_assets.py` mit: 55 passed.
- Akzeptanzzählungen: `hinweise-` in review.spec.ts 10, `hintsAcknowledged` in helpers.ts 2, `index_failed` in review.spec.ts 3, `hinweise-` im Tor 18.
- Voller Lauf `uv run pytest -q` (Ausgabe in Datei): 3151 passed, 217 skipped, Exit-Code 0 (279 s).
- `ruff check --no-cache .` grün, `ruff format --check --no-cache .` 198 Dateien unverändert, `ruff check ../scripts ../ci` grün, `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` 0 Fehler, `vulture` Exit 0.

### Lokaler Playwright-Lauf mit echtem Exit-Code

Echtes Nextcloud 33.0.8 (Docker, SQLite), App mit frisch gebautem Bündel, Nutzer und Sprachen wie ci/seed.sh, echter Katalog über NC_ROOT. Ohne Backend: ein PHP-Skript im Container hielt das Backend-Urteil frisch und setzte neue Aufträge auf review, ein Node-Proxy lieferte Seite 1 als neutrales Bild; Seite 2 und alle Fälschungen kommen aus der Suite selbst. Ausgabe je Lauf in Datei, `EXIT=` aus `npx playwright test`.

- Hinweis-Test, zwölf Projekte: 12 passed, EXIT=0 (Endstand mit Umriss-CSS).
- FORGED-Schleife plus 503/401, zwölf Projekte: 24 passed, EXIT=0 (19,6 min).
- Bilder je Zustand, auf der Platte gezählt (anderes Muster als das Tor, Dateiliste statt Regex über die Spec): hinweise-liste, hinweise-sprung, hinweise-kenntnisnahme, hinweise-gesperrt-409, hinweise-alle-woerter, lauf-indexing, lauf-reading_images, fehlgeschlagen-index_failed je 12/12, zusammen 96 neue Bilder, fehlend 0. Positivkontrolle: ein absichtlich nicht vorhandener Zustand meldet 0/12 und 12 fehlende.
- Positivkontrolle der Markierungsprüfung: auf dem alten CSS scheiterte sie mit 1,01:1 (hell) bzw. im ersten Fix mit 2,78:1 (dunkel), erst der zweifarbige Rand besteht.
- Positivkontrolle des Bildhelfers: ohne eigenen Scrollbereich scheiterte der Klick auf "Zurück zu Seite 1" mit "element is outside of the viewport", das erste Sprungbild zeigte die Markierung nicht.
- Sichtprüfung einzelner Bilder (de-w375-light 409, fr-w1280-dark Sprung, fr-w375-light reading_images, de-du-w375-light index_failed): Umlaute echt, Texte aus dem Katalog, Markierung sichtbar, Bild vollständig.

Die Bilder des CI-Laufs (deploy-harp, echte Seite 1) entstehen nach dem Push in 03-17, die Abnahme in 03-18.

## Deviations from Plan

### Auto-fixed Issues

**1. [Regel 1 - Bug] Prüfseite unter Nextcloud 33 nicht scrollbar**
- **Gefunden in:** Task 1, lokaler Lauf (Klick auf "Zurück zu Seite 1" scheiterte, Sprungbild ohne Markierung)
- **Ursache:** `#content` ist ab Nextcloud 33 `position: fixed` mit `overflow: clip` (gemessen: Höhe 842, Inhalt 1553); die Seite scrollt nicht, alles unter dem ersten Bildschirm war für Nutzer unerreichbar, `fullPage` lieferte nur das Sichtfenster (Owner-Lehre Abschnittsbild bestätigt).
- **Fix:** `#pii-review` mit `height: 100%`, `overflow-y: auto`, `box-sizing: border-box`; `screenshot()` vergrößert das Sichtfenster um den Überlauf und prüft die Lage benannter Elemente.
- **Dateien:** php/css/review.css, ci/playwright/helpers.ts
- **Commits:** e34ec94, 853eba7

**2. [Regel 1 - Bug] Markierung der Fundstelle praktisch unsichtbar**
- **Gefunden in:** Task 1, Sichtprüfung des Sprungbilds
- **Ursache:** `--color-error` ist ab Nextcloud 33 der helle Fehlerhintergrund (gemessen rgb(255,231,231), 1,01:1 auf grauer Seite). Im dunklen Thema erreicht auch die Randfarbe des Fehlerzustands (rgb(255,80,80)) auf der nie invertierten hellen Seite nur 2,78:1.
- **Fix:** Rand `var(--color-border-error, var(--color-element-error))` plus `outline` in `--color-main-background` (flach, kein Schatten, keine eigene Farbe; die Tore "keine Farbwerte" und "kein Schatten" in test_ui_assets.py bleiben grün). Spec misst beide Tönungen auf grauer und weißer Seite, eine muss 3:1 erreichen.
- **Dateien:** php/css/review.css, ci/playwright/review.spec.ts
- **Commits:** e34ec94, 853eba7

**3. [Regel 3] translated() und "Page %s" im Französischen**
- **Gefunden in:** Task 1, beim Prüfen der Kataloge
- **Problem:** "Page %s" lautet im freigegebenen französischen Katalog wie die Quelle, translated() hätte das als fehlende Übersetzung abgelehnt; n()-Sätze haben keinen einfachen Schlüssel.
- **Fix:** Option `sameAsSource` (Schlüssel muss trotzdem im Katalog stehen) und `translatedPlural()`.
- **Commit:** 853eba7

Außerhalb der Dateiliste des Plans: php/css/review.css (Fixes 1 und 2). Kein Text geändert, alle Sätze kommen weiter nur aus den freigegebenen Katalogen.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche. T-03-42: expectNoCanary vor jedem neuen Bild, Seite 2 ist ein im Browser gezeichnetes graues Bild ohne Inhalt, Hinweise tragen nur Wort, Seite, Rechteck, Anzahl. T-03-43: Zusicherung je Zustand und je Wort über translated(), Tor mit Selbsttests und gezählter Positivkontrolle.

## Offene Punkte für 03-15, 03-17 und 03-18

- 03-17: Die neuen Bilder im deploy-harp-Lauf nachzählen (erwartet 96 neue Bilder, je Zustand 12); die Laufzeit des Hauptschritts wächst um rund 12 x 20 s für den Hinweis-Test, globalTimeout 90 min im Blick behalten.
- 03-17: Die Karte index_failed hier nur gefälscht (Plan). Echte Auslöser sind bekannt (sh-1.docx, sh-2.docx, 1800107.pdf, deferred-items.md); deren Fix kommt vor 03-17, danach lösen sie index_failed nicht mehr aus.
- 03-18: Die Prüfseiten-Bilder sind erstmals vollständig (vorher endete jedes Bild am ersten Bildschirm); die früher abgenommenen Prüfseiten-Bilder neu ansehen. Ob Einstellungen und Dateien dasselbe Abschneiden zeigen, ist nicht geprüft (deferred-items.md).
- 03-18: Optik der zweifarbigen Markierung (roter Rand mit Umriss in der Grundfarbe) gemeinsam abnehmen.

## Self-Check: PASSED

- FOUND: ci/playwright/helpers.ts, ci/playwright/review.spec.ts, backend/tests/test_playwright_contract.py, php/css/review.css
- FOUND: e34ec94, 853eba7, 3467943
