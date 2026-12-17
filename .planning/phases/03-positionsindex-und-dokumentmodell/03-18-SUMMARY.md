---
phase: 03-positionsindex-und-dokumentmodell
plan: 18
subsystem: ui-abnahme
tags: [DOC-03, D-03-01, T-03-47, owner-abnahme, playwright]
requires:
  - phase: 03-16
    provides: Playwright-Raster der acht neuen Zustände in zwölf Projekten
  - phase: 03-17
    provides: grüner Lauf auf beiden Architekturen, Artefakt des deploy-harp-Laufs
provides:
  - "Abnahmevermerk der Hinweis-Darstellung vom 17.12.2026 (Owner, gemeinsam per Playwright)"
  - "zwei Darstellungsfehler aus der Abnahme behoben und mit Tests verankert (e38a817, 021ba8c, 13a3e11)"
  - "ci/deploy-php.sh: lokaler Deploy mit Versionsschritt, damit keine Messung einen alten Bündelstand trifft"
affects: [04, 07]
tech-stack:
  added: []
  patterns:
    - "UI-Abnahme im richtigen Raster verankern: der Sprungfehler war bei 375 px unsichtbar, erst 1280 px zeigte Scroll- und Layoutfehler"
    - "Vor jeder Handmessung einer frisch gebauten Nextcloud-App den ausgelieferten Stand per sha256 belegen und im kalten Profil messen"
key-files:
  created:
    - ci/deploy-php.sh
  modified:
    - php/src/ReviewPlaceholder.vue
    - php/css/review.css
    - ci/playwright/review.spec.ts
    - ci/playwright/helpers.ts
    - CONTRIBUTING.md
---

# 03-18: Gemeinsame UI-Abnahme der Hinweis-Darstellung

## Abnahmevermerk

Der Owner hat die Hinweis-Darstellung der Phase 3 am **17.12.2026** gemeinsam per Playwright
abgenommen. Grundlage: der lokale echte Aufbau (Nextcloud 34.0.3 mit HaRP und Backend-Abbild)
auf dem Stand der Zweigspitze, bestätigt durch den grünen CI-Lauf **50150208009**
(Deploy through HaRP) und **50150208156** (Sandbox and network proof) auf SHA 13a3e11;
beide meldeten `completed success`, dazu Python gates, PHP gates und Security scans grün.

Geprüfte Zustände: hinweise-liste, hinweise-sprung (alle drei Hinweisarten: hidden_layer,
invisible_text, offpage_text), hinweise-kenntnisnahme, hinweise-alle-woerter,
lauf-indexing, lauf-reading_images sowie die Stufen Warteschlange, Prüfung, Kopie und
Bestätigung. Breiten 375, 768 und 1280 px, hell und dunkel, Hochkontrast, in DE, EN und FR.
Wortlaut je Zustand gegen 03-TEXTS.md geprüft.

**Ausdrücklich gesehen und abgenommen:** Hinweise aus DOCX und ODT ohne Seitenlage haben
keinen Sprungknopf (Owner-Antwort F3 aus 03-03; die Zuordnung zum Vorschau-PDF kommt erst in
Phase 7). Beleg: `04-de-375-office-ohne-sprung.png`. Der Owner hat diesen Zustand gesehen und
die Darstellung ohne Sprungknopf angenommen.

## Mängel aus der Abnahme

Beide Befunde wurden auf ausdrückliche Owner-Freigabe ("Sofort beheben") noch in dieser Runde
behoben, nicht in eine Lückenrunde verschoben.

| # | Fläche | Zustand | Sprache | Breite | Befund | Behebung |
|---|--------|---------|---------|--------|--------|----------|
| M-03-18-01 | Prüfseite, Sprung zur Fundstelle | hinweise-sprung | alle drei | 1280 px (bei 375 px unsichtbar) | `jumpTo` fokussierte nur die Bildunterschrift, die Markierung blieb außerhalb des Sichtfensters | `revealMark()` vor dem Fokus, `focus({ preventScroll: true })`, Nachholen in `onImageLoad` (e38a817) |
| M-03-18-02 | Prüfseite, Markierung und Lesespalte | hinweise-sprung, hinweise-liste | alle | 375, 768, 1280 px | Hinweis ohne Breitenangabe ergab einen Strich von wenigen Pixeln; `#pii-review` nutzte die zugeteilte Breite nicht | Rechteck ohne Breite markiert die ganze Zeile (`MIN_MARK_WIDTH`), `flex: 1 1 0` und `min-width: 0` auf `#pii-review` (021ba8c) |

Owner-Entscheide dazu: ganze Zeile markieren statt Mindestbreite; Lesespalte bleibt bei 960 px.

Beide Fixes sind im echten Fenster nachgemessen (Bilder `fix3-*` in `C:\Users\Student\abnahme\`)
und mit Tests verankert: Sprungtest über drei Hinweise je zweimal, Breitentest über alle zwölf
Zustände (13a3e11, `ci/playwright/review.spec.ts`).

## Nicht herstellbar

Der Zustand `fehlgeschlagen-index_failed` ließ sich im lokalen Aufbau nicht gezielt auslösen.
Die Karte ist durch das Playwright-Raster aus 03-16 abgedeckt (12 Projekte, Wortlaut gegen den
Katalog) und bleibt als offener Punkt der Handabnahme vermerkt; sie ist kein Blocker für den
Phasenabschluss.

## Lehren

- Ein UI-Test muss im Raster verankert sein, in dem der Fehler sichtbar wird. Der Sprungfehler
  war bei 375 px unsichtbar, weil dort kaum gescrollt wird.
- Eine frisch gebaute Nextcloud-App wird nicht gemessen, bevor der ausgelieferte Stand per
  sha256 belegt und ein kaltes Profil benutzt ist: die Skript-URL ändert sich beim Neubau nicht
  (`max-age=15778463, immutable`), die JS-Kennung hängt an den installierten App-Versionen.
  Daraus entstand `ci/deploy-php.sh`, das die Version bei jedem lokalen Deploy erhöht
  (0.1.0 zu 0.1.0.1 zu 0.1.0.2, Skript-URL `?v=8324c89d-0` zu `?v=5399f6b8-0` zu `?v=80ae1087-0`).

## Bedrohungen

T-03-47 (Fläche abgenommen, die niemand gesehen hat): gemindert. Das Vertragstor aus 03-16
sichert, dass jeder Zustand und jedes der 26 Wörter im Raster vorkommt; dieser Vermerk nennt
Datum und Lauf-Nummern.
