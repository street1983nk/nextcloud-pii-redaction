---
phase: 03-positionsindex-und-dokumentmodell
plan: 04
status: complete
subsystem: backend-render
tags: [render, seitenbilder, route, dpi-deckel, tdd]
requires:
  - "02: Render-Kind für Seite 1, Seitenroute nur Seite 1, limits.MAX_PAGES und MAX_RENDER_PIXELS"
provides:
  - "backend/src/pii_redaction_backend/workers/render.py: Render-Kind für alle Seiten bis MAX_PAGES, dpi je Seite unter MAX_RENDER_PIXELS, meta.json {pages, width, height, reduced}"
  - "backend/src/pii_redaction_backend/workers/pagefiles.py: page_name(n), die eine Namensregel für Seitenbilder"
  - "backend/src/pii_redaction_backend/runner/runner.py: page_file(n), _read_meta mit geprüftem reduced"
  - "backend/src/pii_redaction_backend/api/pages.py: GET /jobs/{id}/pages/{n}.png für 1 <= n <= MAX_PAGES"
affects: [03-10, 03-13, 03-14]
tech-stack:
  added: []
  patterns:
    - "Eine Namensregel in einem Modul nur aus der Standardbibliothek, das Kind und Server gemeinsam importieren (der Server importiert kein Kindmodul)"
    - "Rückleseprobe der Pixelzahl aus dem PNG-Kopf (IHDR), nicht über PyMuPDF"
key-files:
  created:
    - backend/src/pii_redaction_backend/workers/pagefiles.py
  modified:
    - backend/src/pii_redaction_backend/workers/render.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/src/pii_redaction_backend/api/pages.py
    - backend/tests/test_render.py
    - backend/tests/test_runner.py
    - backend/tests/test_api_routes.py
decisions:
  - "page_name liegt in workers/pagefiles.py statt in render.py: der bestehende Wächter test_the_runner_imports_no_parser verbietet dem Runner jeden Import von workers.render; render.py importiert page_name von dort (Ausweg aus dem Plan)"
  - "dpi je Seite: min(dpi, floor(72 * sqrt(MAX_RENDER_PIXELS / Fläche))), danach schrittweise gesenkt, bis die gerundete Pixelbox passt; unter MIN_DPI scheitert das Kind mit 2; nach dem Rendern zweite Prüfung der echten Pixelzahl"
  - "meta.json ist geschlossen: reduced ist Pflicht, ganze Zahlen 1 bis pages, jede einmal; ein Verstoß wird render_failed"
  - "Über MAX_PAGES: nur meta.json, width/height von Seite 1 aus der Pixelbox ohne Rendern"
metrics:
  duration: 15 min
  completed: 2026-12-16
  tasks: 2
  files: 7
---

# Phase 3 Plan 04: Alle Seitenbilder und Seitenroute n Summary

Das Render-Kind schreibt im Analyseschritt `page-1.png` bis `page-n.png` für jede Seite bis zur Seitengrenze, senkt die dpi je Seite, wenn das Bild sonst über 50 MP läge, und nennt solche Seiten in `meta.json` unter `reduced`; die Backend-Route liefert jede Seite von 1 bis 300 über eine einzige Namensregel `page_name(n)`.

## Erledigt

| Task | Name | Commits | Dateien |
|---|---|---|---|
| 1 | Render-Kind für alle Seiten mit dpi-Deckel | fca3781 (RED), 95dd9e8 (GREEN) | workers/render.py, tests/test_render.py |
| 2 | Runner und Seitenroute auf Seite n | 715b6cc (RED), 4080663 (GREEN) | workers/pagefiles.py, runner/runner.py, api/pages.py, tests/test_runner.py, tests/test_api_routes.py |

## Belege

- `tests/test_render.py`: drei A4-Seiten ergeben genau page-1 bis page-3 und `reduced == []`; eine 4500-pt-Seite wird gesenkt gerendert (`reduced == [2]`), Breite und Höhe aus dem IHDR-Kopf gelesen: Produkt höchstens 50 MP, Seite über 7000 px (also die größte passende dpi, nicht MIN_DPI); 301 Seiten ergeben nur meta.json; eine 14 400-pt-Seite an Stelle 3 beendet das Kind mit 2 und löscht die schon geschriebenen Seiten 1 und 2.
- `tests/test_runner.py`: der Render-Aufruf bekommt den Auftragsordner als outdir; nach der Analyse liegen genau page-1.png und page-2.png; nach purge ist der Ordner weg und keine page-*.png bleibt; `_read_meta` lehnt fehlendes oder kaputtes `reduced` ab (8 Fälle), ein kaputtes `reduced` aus dem Kind wird render_failed; too_many_pages und "genau 300 Seiten geht in die Prüfung" bleiben grün.
- `tests/test_api_routes.py`: Seite 2 und Seite 300 mit 200 und no-store; Seite 0, 301 und -1 mit 404, obwohl page-0.png und page-301.png im Ordner liegen (die Bereichsprüfung allein weist ab); fehlendes Bild und unbekannter Auftrag 404. Die Testdateien werden von Hand benannt, nicht über page_file (Gegenprobe nicht mit dem Muster der Umsetzung).
- Gates: ruff check und format, pyright basic (latest, 0 Fehler), vulture grün; voller pytest-Satz 2584 bestanden, 192 übersprungen, Exit 0 (Lauf mit Exit-Code in Datei).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] page_name in eigenes Modul workers/pagefiles.py**
- **Found during:** Task 2
- **Issue:** Der bestehende Wächter `test_the_runner_imports_no_parser` verbietet dem Runner jeden Import eines Kindmoduls, `workers.render` steht in dieser Liste. Ein Import von `render.page_name` hätte die Sicherheitsregel gebrochen.
- **Fix:** Der im Plan vorgesehene Ausweg: `page_name` steht in `workers/pagefiles.py` (nur Standardbibliothek), `render.py` und `runner.py` importieren es von dort. `render.page_name` bleibt als importierter Name erreichbar; ein Test belegt `render.page_name is pagefiles.page_name`.
- **Folge für die Abnahme:** Das Kriterium `grep -c "def page_name" render.py` ergibt 0 statt 1, die Definition steht genau einmal in pagefiles.py. Der Plan erlaubt diesen Ausweg ausdrücklich ("die Namensfunktion in ein kleines Modul workers/pagefiles.py ziehen").
- **Commit:** 4080663

**2. [Rule 1 - Bug im Test] Pixelprobe über PNG-Kopf statt PyMuPDF**
- **Found during:** Task 1 (GREEN)
- **Issue:** Der RED-Test las das gesenkte Bild mit PyMuPDF zurück; PyMuPDF skaliert ein Bilddokument nach der eingebetteten Auflösung und meldete 4501 px statt der echten Breite.
- **Fix:** Breite und Höhe direkt aus dem IHDR-Kopf der PNG-Datei, ohne Bildbibliothek; das ist zugleich die unabhängigere Gegenprobe.
- **Commit:** 95dd9e8

## Hinweise für Folgepläne

- Fehlerpfad: Nach `_fail` bleiben Seitenbilder in diesem Plan liegen (`_remove_sources` behält sie). Über das Verhalten im Fehlerpfad trifft dieser Plan keine Aussage und testet es nicht; das Löschen der PNG im Fehlerpfad entscheidet und testet 03-13.
- `reduced` gibt `_read_meta` als viertes Element zurück; der Runner nimmt es heute als `_reduced` entgegen und nutzt es nicht (Anzeige, kein Hinweis).
- Ob die Wanduhr 60 s des Profils render für 300 Seiten reicht, misst 03-14 im Container; das Profil ist unverändert.
- Der echte Kindlauf im Jail (`test_analyze_through_the_real_render_child`) läuft nur unter Linux und war hier übersprungen; er prüft weiter `pages == 2`.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche über das Bedrohungsregister hinaus: T-03-06 (n nur als int, Bereich 1 bis MAX_PAGES, Name nur über page_file, Tests mit 0, 301, -1 bei vorhandener Datei) und T-03-07 (dpi je Seite unter MAX_RENDER_PIXELS, zweite Prüfung der echten Pixelzahl, Seitengrenze vor dem Rendern, Profil unverändert) sind umgesetzt.

## TDD Gate Compliance

Beide Tasks mit RED-Commit (`test(03-04)`) vor GREEN-Commit (`feat(03-04)`). In Task 2 liefen die 404-Wächter der Route und der render_failed-Test für ein kaputtes `reduced` schon im RED-Stand grün (der erste, weil der alte Code jedes n außer 1 abwies; der zweite aus einem anderen Grund, dem fehlenden meta.json); beide sind Wächter, ihre Wirkung belegt der GREEN-Stand, in dem gültige meta.json-Dateien in die Prüfung gehen.
