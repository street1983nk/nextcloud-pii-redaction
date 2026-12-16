---
phase: 03-positionsindex-und-dokumentmodell
plan: 10
subsystem: php-review-page
tags: [hints, review, acknowledgment, l10n, vue, D-03-01, DOC-03, DOC-04]
requires:
  - 03-03 (freigegebene Texte 03-TEXTS.md)
  - 03-04
  - 03-08 (JobHintMapper, ACTION_HINTS_ACKNOWLEDGED, JobService::hintsAcknowledged)
provides:
  - Sichtfelder hints und hintsAcknowledged in view, Anfangszustand und Statusantwort (nur in review)
  - POST /review/{jobId}/hints/seen
  - Sperre 409 hintsPending in ReviewController::placeholder
  - Seitenbild n fuer 1 <= n <= pagesTotal
  - Sammelbereich "Nicht sichtbare Inhalte", Sprung mit Markierung, Haken, Stufen indexing/reading_images, Karte index_failed
  - 45 Saetze plus Pluralform in 8 Katalogdateien
affects:
  - 03-13 (Backend liefert hints mit ack(review), reading_images-Zaehler)
  - 03-16 (Playwright-Bilder), 03-17 (phpunit in php.yml), 03-18 (Abnahme)
tech-stack:
  added: []
  patterns:
    - "Worttabelle als Record<HintType, string> in einem .ts-Modul, damit tsc ein fehlendes Wort als Fehler meldet (vue-Dateien prueft tsc hier nicht)"
    - "Kenntnisnahme ueber hintsAcknowledged (Zeitvergleich), nie ueber hasAction"
key-files:
  created:
    - php/src/hintWords.ts
  modified:
    - php/lib/Service/JobService.php
    - php/lib/Controller/JobController.php
    - php/lib/Controller/ReviewController.php
    - php/tests/Unit/ReviewControllerTest.php
    - php/tests/Unit/JobServiceTest.php
    - php/tests/Unit/JobControllerTest.php
    - php/src/ReviewPlaceholder.vue
    - php/css/review.css
    - php/l10n/{de,de_DE,en,fr}.{json,js}
    - backend/tests/test_ui_assets.py
    - backend/tests/test_trilingual.py
decisions:
  - "hints/seen schreibt das Ereignis nur, wenn hintsAcknowledged false ist: zweiter Klick auf dieselbe Liste schreibt nichts, nach einer Wiederanalyse wird ein neuer Haken geschrieben"
  - "Sprungknopf nur bei Hinweisen mit Seite UND Flaeche (03-TEXTS.md Gruppe 1, Owner F3); Hinweise ohne Seite zeigen 'Ohne Seitenlage'"
  - "Stufe indexing zeigt keinen Zaehler (03-TEXTS.md Gruppe 4 hat dafuer keinen Satz), reading_images zaehlt Seiten mit Bildern"
metrics:
  duration: 50 min
  completed: 2026-12-16
  tasks: 3
  files: 21
---

# Phase 3 Plan 10: Sammelbereich, Kenntnisnahme, Seitenbilder, Kataloge Summary

Die Prüfseite zeigt die Hinweise eines Auftrags im Bereich "Nicht sichtbare Inhalte" (Art, Lage, Anzahl, Sprung mit roter Markierung), die Kopie ist bis zum gespeicherten Haken gesperrt, und zwar im Browser und serverseitig (409 hintsPending). Seitenbilder 1 bis pagesTotal sind mit derselben Rechtekette abrufbar, alle freigegebenen Sätze stehen wortgleich in den acht Katalogdateien.

## Tasks

| Task | Inhalt | Commit |
|------|--------|--------|
| 1 | Sicht/Statusantwort mit hints und hintsAcknowledged (nur review), Route hints/seen, Sperre in placeholder(), pageImage für 1 <= n <= pagesTotal, 17 neue bzw. geänderte phpunit-Fälle | 9f1e4e3 |
| 2 | Vue: Sammelbereich `pii-hints` (h3, ul), Worttabelle in `hintWords.ts`, Sprung mit Markierung aus rect/10000 in Prozent, Fokus auf Bildunterschrift und zurück zum Eintrag, NcCheckboxRadioSwitch-Haken mit POST, gesperrter Knopf mit sichtbarem Satz, Karte bei 409 hintsPending, "Seite n von m", Stufen indexing/reading_images, Karte index_failed | d5c71df |
| 3 | Kataloge DE, de_DE, EN, FR (json und js), alte Schlüssel "Page 1 of %s", "Page 1", "Page 1 cannot be loaded" entfernt | c4e4eda |

## Belege

- `test_php_gates` 48 grün; `test_trilingual`, `test_public_texts`, `test_ui_assets`, `test_php_gates` zusammen 124 grün.
- `npm run typecheck` und `npm run build` ohne Fehler.
- Gegenprobe Worttabelle: Eintrag `field_code` testweise entfernt, `tsc` bricht mit TS2741 ab (Exit 2); wiederhergestellt, Exit 0.
- Wortliste `hintWords.ts` gleich `HintType.php` und gleich den ersten 26 Werten von `index/model.py` (26/26, Skript im Scratchpad).
- Katalogzählung: der Schreiber (Python, Tabellenparser) prüfte vorher, dass json und js der Bestandsdateien byte-gleich aus dem eigenen Ausgabeformat entstehen; danach 180 Schlüssel je Sprache, alle 45 neuen Sätze plus `_%n occurrence_::_%n occurrences_` vorhanden, alte Schlüssel weg.
- Unabhängige Gegenprobe (awk-Spaltenschnitt plus node, anderes Muster als der Schreiber): 208 Vergleiche EN/DE/de_DE/FR gegen 03-TEXTS.md, 0 Abweichungen bei den neuen Sätzen (Befund zu einem Bestandssatz siehe unten).
- Gedankenstriche U+2013/U+2014 in `php/l10n/*.json`: je 0.
- `grep -c "pii-hints" ReviewPlaceholder.vue` 10, `v-html` 0, `$n !== 1` in ReviewController 0, `hints/seen` vorhanden.
- ruff check, ruff format --check, pyright (latest) 0 Fehler, vulture grün.
- Voller pytest: 2867 passed, 193 skipped, Exit 0 (Ausgabe in Datei, nicht abgeschnitten).

**CI-Grenze ehrlich:** Kein PHP lokal. phpunit, php -l und die neuen PHP-Fälle laufen erst in php.yml (Plan 03-17). Die Vue-Darstellung wird in 03-16 per Playwright belegt, Abnahme in 03-18.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Worttabelle in eigenes TS-Modul `php/src/hintWords.ts`**
- Issue: `tsc -p tsconfig.json` prüft nur `src/**/*.ts`, nicht die .vue-Datei; ein Record im SFC hätte die Forderung "fehlendes Wort bricht die Typprüfung" nicht erfüllt.
- Fix: HINT_TYPES, HintType, hintLabel (Record) und parseHints liegen im .ts-Modul, die Vue-Datei importiert sie. Gegenprobe siehe Belege.
- Commit: d5c71df

**2. [Rule 3 - Blocking] Stile in `php/css/review.css`, DOM-Vertrag in `test_ui_assets.py`**
- Issue: Markierung und Sammelbereich brauchen Stile (die Seite hat keinen SFC-Stil); der DOM-Vertragstest verlangte wörtlich "/page/1", die Route trägt jetzt die angezeigte Seite.
- Fix: neue Klassen mit Nextcloud-Variablen (`--color-error`, `--color-border`, kein Farbwert, kein Schatten); Vertrag auf "/page/{n}" umgestellt.
- Commit: d5c71df

**3. [Rule 3 - Blocking] "En-tête" in die Erlaubnisliste französischer Bindestriche**
- Issue: `test_every_plain_french_hyphen_is_on_the_allow_list` schlug beim freigegebenen Hinweiswort `unused_header_footer` an; 03-TEXTS.md stellt ausdrücklich fest, dass der Bindestrich eine Wortfuge ist und U+2011 nicht greift.
- Fix: Eintrag mit Begründung in FRENCH_PLAIN_HYPHENS, Pin der Liste auf `{"peut-être", "En-tête"}` erweitert.
- Commit: c4e4eda

**4. [Rule 2 - Correctness] Rückknopf auch auf der Fehlerkarte des Seitenbilds**
- Issue: Scheitert das Bild einer Seite n, verschwindet die Abbildung samt "Zurück zu Seite 1"; der Nutzer käme nicht mehr zu Seite 1.
- Fix: Knopf "Zurück zu Seite 1" zusätzlich in der Warnkarte, wenn n nicht 1 ist.
- Commit: d5c71df

**5. Meldetext von expectInitiator** von "decides on the signature" auf "decides on the job" verallgemeinert (nun auch von acknowledgeHints genutzt; kein Test hing am Text).

## Befunde für den Owner

- **03-TEXTS.md Gruppe 5, Bestandssatz:** Die Zeile "Benachrichtigung Text (besteht, geprüft)" nennt DE "Die Prüfseite zeigt den Grund.", im Katalog steht seit Phase 2 "Den Grund nennt die Prüfseite.". Der Katalog wurde nicht geändert (Bestandssätze bleiben laut 03-TEXTS.md unverändert); die Abschrift in 03-TEXTS.md ist ungenau. Gefunden nur durch die unabhängige Gegenprobe.
- Der Plan nennt "Stufenzeilen indexing und reading_images mit dem Zähler"; 03-TEXTS.md (freigegeben) sieht für indexing keinen Zähler vor. Umgesetzt nach 03-TEXTS.md.

## Known Stubs

Keine. Bis 03-13 liefert das Backend noch keine Hinweise; der Sammelbereich bleibt dann leer und die Kopie ohne Pflicht, das ist das vorgesehene Verhalten ohne Hinweise.

## Threat Flags

Keine neue Fläche außerhalb des Plans: hints/seen und Seitenbild n sind im Threat-Register (T-03-22 bis T-03-25) und mit recheckMember/forMember, Status review, CSRF und no-store abgesichert.
## Self-Check: PASSED
