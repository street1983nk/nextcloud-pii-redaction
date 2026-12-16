---
phase: 03-positionsindex-und-dokumentmodell
plan: 02
subsystem: backend-index
tags: [index, normalisierung, unicode, geschlossene-listen, tdd]
requires: []
provides:
  - "backend/src/pii_redaction_backend/index/model.py: HintType (26 Wörter), Origin, Visibility, Hint, PageInfo, Anchor, Grenzwerte"
  - "backend/src/pii_redaction_backend/index/normalize.py: normalize, join_units, Stream, raw_span, casefold_view, search"
affects: [03-05, 03-07, 03-08, 03-09, 03-11, 03-12, 03-13, 03-14]
tech-stack:
  added: []
  patterns:
    - "NFKC je Gruppe aus Basiszeichen plus kombinierenden Zeichen, jedes Ausgabezeichen zeigt auf seine Rohgruppe"
    - "raw_span von min bis max der Gruppen, entfallene Zeichen dazwischen eingeschlossen"
    - "Groß/Klein nur über casefold_view mit eigener Karte; search ist der eine Suchweg"
key-files:
  created:
    - backend/src/pii_redaction_backend/index/__init__.py
    - backend/src/pii_redaction_backend/index/model.py
    - backend/src/pii_redaction_backend/index/normalize.py
    - backend/tests/test_index_model.py
    - backend/tests/test_index_normalize.py
  modified: []
decisions:
  - "Hint.page ist 1-basiert (page >= 1), passend zu 03-04 (Route 1 <= n <= Seitenzahl) und 03-13 (ocrPages in 1..pages)"
  - "Stream.unit_starts hält den Roh-Startindex je Einheit, damit 03-05 Stromindizes per Bisektion auf (Einheit, Rohindex) abbilden kann"
  - "DROP-Zeichen bilden immer eine eigene Gruppe und ziehen keine folgenden kombinierenden Zeichen mit; ein kombinierendes Zeichen danach wird eigene Gruppe, so erreicht nie ein U+00AD den Strom"
  - "PageInfo prüft n >= 1, endliche positive Maße, Drehung 0/90/180/270 und sechs endliche Matrixwerte (Rule 2)"
metrics:
  duration: 35 min
  completed: 2026-12-16
  tasks: 1
  files: 5
---

# Phase 3 Plan 02: Index-Verträge und Normalisierung mit Rückabbildung Summary

Paket `index` mit den geschlossenen Listen (26 Hinweiswörter, 7 Herkünfte, Sichtbarkeits-Bitmaske) und einer Normalisierung (NFKC je Zeichengruppe, DROP/SPACE-Regeln), deren Offset-Karte jede gefundene Spanne inklusive entfallener Zeichen exakt auf die Rohzeichen zurückführt; `search` ist der eine Suchweg über den normalisierten, casefoldeten Strom.

## Ergebnis

- `model.py`: `HintType` mit genau den 26 Wörtern der Kontextliste in Reihenfolge (`image_dropped` bewusst nicht enthalten, siehe Plan), `Origin`, `Visibility` (IntFlag), `Hint` mit Bereichsprüfung in `__post_init__` (Wort aus der Liste, page >= 1, rect nur mit page, vier ganze Zahlen 0 bis 10000, x0 <= x1, y0 <= y1, count 1 bis 10_000_000, bool wird abgelehnt) und `to_answer()` mit genau type/page/rect/count, `PageInfo`, `Anchor`, Grenzwerte als `Final`.
- `normalize.py`: `normalize`, `join_units` (Trennzeichen "\n" mit leerer Gruppe (k, k), Rohindizes durchgezählt), `raw_span` (min bis max, wirft bei leerer oder verkehrter Spanne), `casefold_view` (ß wird ss, Karte auf normalisierte Indizes), `search` (Query mit derselben Normalisierung und Faltung, nicht überlappende Treffer als Rohbereiche, leere Query ergibt keinen Treffer).
- 58 Tests: alle Einzelfälle aus `<behavior>` mit von Hand aus den Unicode-Tabellen geschriebenen Erwartungen (nie mit dem Code berechnet) plus drei Eigenschaftstests mit festem Seed aus `random` (500, 500 und 200 Zeichenketten über Buchstaben, Umlaute, DROP, SPACE, Ligaturen U+FB00 bis U+FB06, kombinierende Zeichen).

## Verifikation

- `uv run pytest -q tests/test_index_model.py tests/test_index_normalize.py`: 58 passed
- `ruff check`, `ruff format --check`: grün; `pyright` (latest, ganzer Satz laut pyproject): 0 errors; `vulture`: Exit 0
- `grep -c "IGNORECASE\|search_for\|\"words\"" normalize.py` = 0; `grep -c "class HintType\|class Origin\|class Visibility" model.py` = 3
- TDD-Gate: RED d91c256 (Importfehler, Paket fehlte) vor GREEN df9740b
- Voller pytest-Satz (`uv run pytest -q`, Ausgabe in Datei): 2550 passed, 192 skipped, Exit 0

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Ein DROP-Zeichen vor einem kombinierenden Zeichen wäre im Strom gelandet**
- **Found during:** Umsetzung (Entwurf aus 03-RESEARCH.md Pattern 2)
- **Issue:** Der Recherche-Entwurf prüft `group not in DROP` auf die ganze Gruppe; "<U+00AD><U+0301>" ist als Gruppe nicht in DROP, NFKC lässt U+00AD stehen, der weiche Trennstrich erreicht den normalisierten Strom und bricht die Suche.
- **Fix:** DROP-Zeichen sind immer eine eigene Gruppe ohne Anhang; zusätzlich filtert `_group_text` DROP-Zeichen aus jeder NFKC-Ausgabe. Test `test_dropped_char_never_reaches_the_stream_even_before_a_combining_char` und Eigenschaftstest (kein DROP/SPACE im Strom).
- **Commit:** df9740b

**2. [Rule 1 - Testfehler] Falsch abgezählter Index im Trennstrich-Fall**
- **Found during:** GREEN
- **Issue:** Der RED-Test nahm die normalisierte Spanne (5, 7) für "er<U+00AD>m"; richtig ist (4, 7) ("e" steht normalisiert an Stelle 4).
- **Fix:** Test korrigiert, dazu drei Lint-Befunde im Test (überflüssiges f, `itertools.pairwise`, `noqa: S311` wie in bomb_builders.py). Im GREEN-Commit mitgeführt.
- **Commit:** df9740b

**3. [Rule 2] Zusätzliche Prüfungen**
- `Hint.page` muss eine ganze Zahl >= 1 sein (1-basiert wie 03-04/03-13), bool wird für page, count und rect abgelehnt; `PageInfo` prüft seine Werte. Der Plan nannte nur die Hint-Regeln für rect und count.

## Known Stubs

Keine. `TINY_PT = 1.0` ist Annahme A9, die laut Plan 03-03 dem Owner vorgelegt wird.

## Threat Flags

Keine neue Angriffsfläche (reine Logik, kein Netz, kein Prozessstart). T-03-03 (raw_span lässt entfallenes Zeichen aus) und T-03-04 (Name mit Nullbreite nicht gefunden) sind mit raw_span über min/max, Eigenschaftstests und dem grep-Tor mitigiert.

## Hinweis für spätere Pläne

- Verträglich mit pdf_offpage_cropbox (03-01): die Normalisierung arbeitet nur auf gelieferten Zeichen, `Visibility.OFFPAGE` ist eine Klasse am Zeichen; was rawdict nicht liefert, muss 03-09 anders beschaffen.
- `search` findet keine Treffer über Einheitsgrenzen hinweg ("\n" dazwischen); Silbentrennung mit hartem Bindestrich am Zeilenende bleibt Aufgabe des Erkennungsmusters (Pattern 2).

## Self-Check: PASSED

- 5 Dateien vorhanden, Commits d91c256 (RED) und df9740b (GREEN) in der Historie.
