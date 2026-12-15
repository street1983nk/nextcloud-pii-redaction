---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 39
status: complete
status_detail: "Complete. Push 15.12.2026 (Owner-Go), deploy-harp-Lauf 49537749693 grün, Owner-Abnahme 15.12.2026 erteilt"
subsystem: ci-playwright, test-infrastructure
tags: [gap-closure, L-02-18, JOB-05, T-02-78, T-02-79, T-02-81, T-02-46, playwright, ui-acceptance]
requires: [02-27, 02-29, 02-30, 02-31, 02-32]
provides:
  [
    Bilder aller acht gefälschten Ablehnungen der Vorprüfung (abgelehnt-<grund>),
    Bild und Satzprüfung fehlgeschlagen-protection_broken,
    Hinweiskarten bereit-makros-entfernt und bereit-besitzerschutz-entfaellt mit Gegenprobe,
    Banner geminderter-schutz-<schicht> für seccomp, landlock, landlock_scope und jail,
    Toast toast-wiederholungsgrenze mit Satzprüfung und Gegenprobe auf den Ausweichsatz,
    translated() einmal in helpers.ts,
    Vertragstor über REFUSAL_TEXTS, Hinweise, Toast und Zeitrahmen,
  ]
affects:
  [
    ci/playwright/helpers.ts,
    ci/playwright/review.spec.ts,
    ci/playwright/admin.spec.ts,
    ci/playwright/fileaction.spec.ts,
    ci/playwright/playwright.config.ts,
    backend/tests/test_playwright_contract.py,
  ]
tech-stack:
  added: []
  patterns:
    [
      Satzprüfung je gefälschtem Zustand über den ausgelieferten Katalog (translated),
      Vertragstor vergleicht die Satzpaare des Tests mit failure() der Vue und startToast.ts (anderes Muster als die Umsetzung),
      Gegenprobe je Hinweis und Toast auf die vertauschte oder Ausweich-Darstellung,
    ]
key-files:
  created: []
  modified:
    - ci/playwright/helpers.ts
    - ci/playwright/review.spec.ts
    - ci/playwright/admin.spec.ts
    - ci/playwright/fileaction.spec.ts
    - ci/playwright/playwright.config.ts
    - backend/tests/test_playwright_contract.py
decisions:
  - "Die Schichtwörter des Admin-Tests prüft der Test gegen die data-layer-Zeilen, die die installierte App rendert (DOM), nicht gegen die Datei php/templates/admin.php: gleicher Wert, aber belegt am ausgelieferten Stand"
  - "Die zwei Hinweiskarten haben keinen Titel (nur .pii-note__text); ihre Zusicherung ist toHaveText(translated(...)) auf dem Satz, das Vertragstor zählt sie über HINT_STATES statt über .pii-note__title"
  - "Zusätzliches Tor: globalTimeout muss unter timeout-minutes des deploy-harp-Jobs bleiben"
metrics:
  duration: "ca. 45 min"
  completed: 2026-12-15
  tasks_done: 2
  tasks_total: 3
---

# Phase 2 Plan 39: Vollständiges Playwright-Artefakt für die UI-Abnahme (L-02-18) Summary

Die Prüfseite fotografiert jetzt alle acht übrigen Ablehnungen der Vorprüfung, protection_broken und beide Hinweiskarten, der Admin-Bereich jedes Banner des geminderten Schutzes und die Dateien-App den Toast der Wiederholungsgrenze; jeder neue Zustand sichert seinen Satz gegen den ausgelieferten Katalog zu, und das Vertragstor hält Liste, Satzpaare und Zeitrahmen fest.

## Status

**Checkpoint Task 3 wartet auf Owner (Push + CI-Lauf + Abnahme).**

- Task 1 und Task 2 sind ausgeführt, lokal grün und committet, nicht gepusht.
- Offen: Owner-Freigabe zum Push des Phasenzweigs, danach ein grüner deploy-harp-Lauf, danach die gemeinsame Abnahme (Task 3).
- Task 3 von Plan 02-25 bleibt offen, bis Task 3 dieses Plans abgenommen ist.

## Tasks

| Task | Name | Commit | Dateien |
| ---- | ---- | ------ | ------- |
| 1 | Karten der Prüfseite vollständig fotografieren | 258963b | ci/playwright/helpers.ts, ci/playwright/review.spec.ts, backend/tests/test_playwright_contract.py |
| 2 | Banner des geminderten Schutzes, Toast der Wiederholungsgrenze, Zeitrahmen | 307ff1f | ci/playwright/admin.spec.ts, ci/playwright/fileaction.spec.ts, ci/playwright/playwright.config.ts, backend/tests/test_playwright_contract.py |
| 3 | Gemeinsame UI-Abnahme auf dem vollständigen Artefakt | offen | (checkpoint:human-verify, blocking) |

### Task 1

- `helpers.ts`: `Forged` kennt `macrosRemoved` und `ownerProtectionDropped` (Standard false, im Anfangszustand und in der Statusantwort). `CATALOGUES` und `translated()` stehen jetzt dort und sind exportiert; review.spec.ts importiert sie, keine zweite Kopie.
- `review.spec.ts`: `REFUSAL_REASONS` (encrypted_pdf, encrypted_document, damaged, too_large, too_many_pages, unsafe_content, unsupported_format, protection_missing) erzeugt `abgelehnt-<grund>`; `protection_broken` steht in `FAILURE_REASONS` (Zustand `fehlgeschlagen-protection_broken`). `REFUSAL_TEXTS` hält neun Paare aus 02-TEXTS.md; `expectRefusalText` sichert Titel (`.pii-note__title`) und Abhilfe (erster `.pii-note__text`) über `translated()` zu und prüft danach Farbe und Kontrast. `bereit-makros-entfernt` und `bereit-besitzerschutz-entfaellt` prüfen genau eine Karte mit ihrem Satz und die Abwesenheit der jeweils anderen (Gegenprobe gegen eine vertauschte Bedingung). Alle neuen Fälle laufen in der bestehenden Schleife, also mit unrouteAll, expectNoCanary und screenshot, ohne neuen Auftrag.
- Vertragstor: neue Zustände in GRID und EXPANDED; `refusal_text_problems` prüft REFUSAL_REASONS gegen die acht Wörter, REFUSAL_TEXTS gegen REFUSAL_REASONS plus protection_broken, jedes Paar gegen `failure()` in ReviewPlaceholder.vue und gegen die Kataloge de_DE, fr und de, die beiden Zusicherungen in `expectRefusalText` und die Hinweisfälle; `translated_problems` verlangt genau eine `function translated` (in helpers.ts, exportiert) und einen Import in jedem Spec, der sie nutzt. Selbsttests je Prüfung auf gekürzter Tabelle, gekürzter Liste, umformuliertem Titel, fehlender Titelzusicherung, nur Farbprüfung, vertauschtem Hinweis, doppelter Definition und fehlendem Import.

### Task 2

- `admin.spec.ts`: Test "Admin: geminderter Schutz je Schicht" mit `DEGRADED_LAYERS = ['seccomp', 'landlock', 'landlock_scope', 'jail']` (landlock_scope aus data-layer im Template, 02-27). Der Test bricht mit Meldung ab, wenn die gerenderten data-layer-Zeilen nicht genau diese Wörter sind. Je Wort: echte Antwort von admin/state mit `sandboxDegraded: [wort]` und unverändertem state, recheck, genau diese Zeile sichtbar, die anderen verborgen, genau ein Banner sichtbar mit Abhilfe-Zeile, Bannerart (jail error, sonst warning), Textfarbe der Statuskante und nicht das gedämpfte Grau, kein Versionsmuster, dann Bild `geminderter-schutz-<wort>`. Gegenprobe mit `[]`: Bereich verborgen, kein Bild.
- `fileaction.spec.ts`: Fall `toast-wiederholungsgrenze` (429, `too_many_conversions`, error) in der Schleife der gefälschten Startantworten; nach 12 s Uhrvorlauf steht der Toast noch; Satz über `translated()` zugesichert, der Ausweichsatz "The analysis could not start. Try again later." als abwesend.
- `playwright.config.ts`: `globalTimeout: 90 * 60_000` mit Begründung (rund fünfzehn Zustände mehr je Projekt, ohne neuen Auftrag, unter dem Jobdeckel 120 Minuten).
- Vertragstor: `toast-wiederholungsgrenze` in GRID["dateien"], Schichtwörter und Präfix-Konstante in EXPANDED["admin.spec.ts"]; `limit_toast_problems` liest beide Sätze aus startToast.ts und prüft Fälschung (429), Satzzusicherung und Gegenprobe; `frame_problems` prüft globalTimeout unter timeout-minutes des deploy-harp-Jobs. Selbsttests je Prüfung, darunter die Form "Ausweichsatz als Erwartung".

## Lokale Verifikation

- `npx tsc --noEmit -p tsconfig.json` in ci/playwright: ohne Fehler (nach beiden Tasks).
- `uv run pytest -q tests/test_playwright_contract.py tests/test_workflows.py`: 82 passed.
- `uv run ruff check --no-cache .`: All checks passed; `ruff format --check`: 158 Dateien formatiert.
- pyright (PYRIGHT_PYTHON_FORCE_VERSION=latest) auf test_playwright_contract.py: 0 errors; vulture Vollsatz: Exit 0.
- Acceptance-greps: `abgelehnt-` 2, `REFUSAL_REASONS` 2, `REFUSAL_TEXTS` 6, `translated` in review.spec.ts 13, `function translated` genau einmal (helpers.ts), `macrosRemoved` und `ownerProtectionDropped` je in helpers.ts und review.spec.ts; `geminderter-schutz-` 1, `sandboxDegraded` 3, `data-layer` 7 in admin.spec.ts; in fileaction.spec.ts `toast-wiederholungsgrenze` 1, `429` 2, `too_many_conversions` 1, `translated` 3; `globalTimeout: 90` 1.
- Die Satzpaare der neuen Zustände stehen in 02-TEXTS.md und in allen drei Katalogen (de_DE, fr, de), geprüft per grep und als Tor im Vertragstest.

## Offen für Task 3 (wartet auf Owner)

- deploy-harp-Lauf nach dem vom Owner freigegebenen Push: Lauf-Nummer, Dauer des Hauptschritts und Zählung der Dateien je Projekt (`*__pruefseite__abgelehnt-*`, `*__pruefseite__bereit-makros-entfernt.png`, `*__pruefseite__bereit-besitzerschutz-entfaellt.png`, `*__admin__geminderter-schutz-*`, `*__dateien__toast-wiederholungsgrenze.png`) gehören hierher.
- Gemeinsame Abnahme per Playwright-Artefakt (drei Breiten, hell und dunkel, DE/EN/FR), Abnahmevermerk mit Datum und Lauf-Nummer, Satz zur Ablösung von Task 3 aus 02-25, Mängel je Fläche, Zustand, Sprache und Breite.

## Deviations from Plan

### Auslegungen

**1. Schichtwörter gegen den gerenderten DOM statt gegen die Datei**
- Der Plan verlangt, das vierte Wort aus php/templates/admin.php zu übernehmen und abzubrechen, wenn 02-27 fehlt. Das Wort `landlock_scope` ist aus dem Template übernommen; der Abbruch prüft die data-layer-Zeilen der installierten App im Browser. Gleiche Wirkung, belegt am ausgelieferten Stand statt an einer Datei im Checkout.

**2. Hinweiskarten ohne Titel**
- Die Kriterienzeile "Zusicherung mit toHaveText(translated( auf .pii-note__title" gilt für die neun Karten mit Titel. Die zwei Hinweiskarten haben nur einen Satz; ihre Zusicherung ist `toHaveText(sentence)` mit `sentence = translated(...)` auf `.pii-note__text`, das Vertragstor prüft sie über HINT_STATES und den Körper von `expectOneHint`.

**3. Importprüfung allgemein statt namentlich**
- `translated_problems` verlangt den Import in jedem Spec, der `translated(` benutzt (in Task 1 nur review.spec.ts, ab Task 2 auch fileaction.spec.ts). So blieb jeder Task-Commit grün.

**4. Zusätzliche Tore (Rule 2)**
- Satzpaare gegen `failure()` der Vue und gegen die drei Kataloge, Toastsätze gegen startToast.ts, globalTimeout unter dem Jobdeckel. Grund: ein umformulierter Satz oder ein zu großer Zeitrahmen fällt lokal auf, nicht erst im CI-Lauf.

Sonst keine Abweichungen.

## Abnahmevermerk (Task 3)

- **Datum:** 15.12.2026. **Lauf:** deploy-harp 49537749693 auf 0da126a0, alle 11 Jobs grün (deploy-harp und upgrade, stable33 bis stable35, amd64 und arm64).
- **Owner-Abnahme:** erteilt am 15.12.2026 ("Abgenommen", nach Galerie-Durchsicht aller Flächen und Zustände). Keine Mängel gemeldet.
- **Vollständigkeit, gezählt am Artefakt playwright-stable35-ubuntu-24.04-sqlite (847 Bilder):** jedes der zwölf Projekte hat 9 abgelehnt-Bilder (8 gefälschte plus der echte wrong_type-Lauf), fehlgeschlagen-protection_broken, bereit-makros-entfernt, bereit-besitzerschutz-entfaellt, toast-wiederholungsgrenze (je 12 gesamt) und 4 geminderter-schutz-Banner (48 gesamt). Neue Bilder je Projekt: 16, über alle zwölf Projekte 192.
- **Dauer des Hauptschritts** (Playwright on the running instance, stable35 amd64 sqlite): 67,5 Minuten (12:27:50 bis 13:35:20 UTC), unter dem neuen Rahmen von 90 Minuten; der CI-Teil der Kriterien von Task 2 ist damit erfüllt.
- **Stichproben der Hauptsitzung vor der Abnahme:** abgelehnt-protection_missing (de, w1280, dunkel), geminderter-schutz-jail (de, 375 px, hell), toast-wiederholungsgrenze (fr, 375 px), bereit-besitzerschutz-entfaellt (de-du, 375 px): Sätze aus dem Katalog, echte Umlaute, Farben und Abhilfezeilen korrekt.
- **Hinweis, kein Mangel:** Die Dokumentvorschau der bereit-Zustände zeigt wie seit 02-23 den Fixture-Inhalt samt Kanarienwert im Vorschaubild; expectNoCanary prüft laut Entwurf nur das DOM ("only the image shows content"), die Fixtures sind erfundene Personen. Identisch im bereits abgenommenen bereit-pdf-Bild, also Altbestand, nicht Teil dieser Runde.
- **Damit ist Task 3 von Plan 02-25 abgelöst und erledigt:** die gemeinsame UI-Abnahme hat auf dem vollständigen Artefakt dieses Laufs stattgefunden.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche: nur Testcode, gefälschte Antworten tragen Wörter der geschlossenen Listen und Booleans (T-02-46), expectNoCanary bleibt vor jedem Bild der Prüfseite (T-02-78).

## Self-Check: PASSED

- FOUND: ci/playwright/helpers.ts, ci/playwright/review.spec.ts, ci/playwright/admin.spec.ts, ci/playwright/fileaction.spec.ts, ci/playwright/playwright.config.ts, backend/tests/test_playwright_contract.py
- FOUND: 258963b, 307ff1f
