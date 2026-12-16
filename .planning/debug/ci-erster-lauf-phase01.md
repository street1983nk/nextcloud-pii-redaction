---
status: awaiting_human_verify
commits: [0cedff1 (C), 604d4e7 (A), 8147c20 (B), 3e1f300 (Runde 3), d099b2d (Toast), 7225e2d (SQLite-Login), ad87843 (Claim RED), 01b1966 (Claim GREEN), 1b773f6 (Service Worker), f1df648 (Namensfilter), 2c21e04 (shellcheck-Pin), 3fd42de (Drift 7), 7df11e2 (Log-Rotation)]
trigger: "Erster Push auf phase-01 (ddfde30) rot: Python gates 43589415716 (shellcheck), Deploy through HaRP 43589415681 (Install-Schritt stable34/35 + Upgrade, stable33 Etag-Schritt, Upgrade stable33 Before-the-update)"
created: 2026-11-14T12:00:00Z
updated: 2026-11-14T21:00:00Z
---

## Current Focus

hypothesis: drei unabhängige Harness-Ursachen (A shellcheck 0.9.0, B notifications ohne vendor/, C sqlite_file erwartet dbname in config.php)
test: shellcheck 0.9.0 lokal (shellcheck-py), Quelltext der Upstream-Zweige per gh api
expecting: shellcheck 0.9.0 lokal grün nach Fix; B und C erst im nächsten CI-Lauf beweisbar
next_action: Fixes committen, Rückmeldung

## Symptoms

expected: python.yml und deploy-harp.yml grün auf phase-01
actual: siehe trigger
errors: siehe Evidence
reproduction: Läufe 43589415716, 43589415681
started: erster Lauf

## Eliminated

## Evidence

- timestamp: 2026-11-14T12:05Z
  checked: Log 43589415716, Schritt "Shell check of the CI scripts"
  found: "SC2015 (info)" in ci/lib.sh:139 und ci/stale.sh:72; "SC2034 (warning): FILE_PDF_ALICE appears unused" u. a. in ci/seed.sh:125-135; shellcheck im Runner "version: 0.9.0"
  implication: SC2034 ist Folge der indirekten Expansion ${!name}; SC2015 meldet nur 0.9.0 (0.11.0 lokal nicht). Lokal mit shellcheck-py==0.9.0.6 exakt nachgestellt.

- timestamp: 2026-11-14T12:10Z
  checked: Logs aller 8 Beine mit rotem "Install Nextcloud and enable AppAPI and notifications"
  found: "Error: Failed opening required '.../apps/notifications/composer/../vendor/autoload.php'" aus OC\Installer->installShippedApps() in maintenance:install
  implication: notifications stable34/stable35 hat composer/autoload.php mit require_once __DIR__ . '/../vendor/autoload.php' (gh api, stable33 hat kein composer/-Verzeichnis); vendor/, lib/Vendor, lib/autoload stehen in .gitignore, entstehen erst durch composer install (post-install-cmd: composer bin all install, mozart compose, dump-autoload). Upstream-CI (phpunit-sqlite.yml) macht ramsey/composer-install im App-Ordner.

- timestamp: 2026-11-14T12:20Z
  checked: Logs stable33 amd64 "Etag binding, changed and deleted original" und upgrade stable33 "Before the update, 0.0.1 is ok and the job is on record"
  found: beide "FAIL: the instance names no data directory or database" (ci/lib.sh sqlite_file)
  implication: server stable33 lib/private/Setup/Sqlite.php schreibt dbname nur, wenn != ConnectionFactory::DEFAULT_DBNAME ('owncloud'); occ config:system:get dbname liefert daher nichts. ConnectionFactory liest getValue('dbname', 'owncloud') und datadirectory mit Default SERVERROOT/data, Datei <datadir>/<dbname>.db.

## Runde 2: Lauf 43590559351 (phase-01 = 8147c20), Schritt "Playwright on the running instance"

Stand: upgrade 4/4 grün; deploy-harp 7/7 rot nur im Playwright-Schritt, je Bein exakt "110 failed, 49 skipped, 141 passed", Fehlerbild in allen Beinen gleich (NC-Version, Architektur und DB egal).

Current Focus (Runde 2):
hypothesis: mehrere unabhängige Harness-Ursachen, keine versions- oder architekturabhängige
next_action: Artefakt playwright-stable34-ubuntu-24.04-sqlite (error-context.md) für Menü-, Papierkorb- und Forge-Fälle auswerten

### Evidence Runde 2

- timestamp: 2026-11-14T14:00Z
  checked: gh run view --log-failed (einmal geladen, lokal ausgewertet), Fehler je Test gruppiert
  found: je Bein 12 Projekte x 9 Tests (+2 nur in en-w1280-light); identische Gruppen in allen 7 Beinen
  implication: deterministische Ursachen in Suite oder App, nicht Timing/NC-Version

- timestamp: 2026-11-14T14:10Z
  checked: notification.spec.ts:71 "Expected: render_failed, Received: unsupported_format"; playwright-core coreBundle.js fetch: Buffer.isBuffer(data) sonst JSON.stringify(data)
  found: helpers.davPut gibt bytes als `data: bytes as never`; ein reines Uint8Array (TextEncoder, new Uint8Array([...])) wird als JSON {"0":37,...} hochgeladen, kein %PDF- am Anfang, sniff.detect -> None -> unsupported_format. fixture() liefert Buffer (readFileSync), daher klappt der normale Upload.
  implication: Harness-Fehler in davPut; Backend klassifiziert richtig

- timestamp: 2026-11-14T14:15Z
  checked: fileaction Toast-Fälle "locator('.toastify.on').last() element(s) not found"; php/node_modules/@nextcloud/dialogs 8.0.0 dist/chunks/toast-*.js
  found: dialogs 8 rendert Toasts als Vue-Komponente: div mit role="alert" (Fehler/Undo, assertive) bzw. role="status", CSS-Module-Klassen (_toast_error_<hash>), Schließen-Knopf NcButton mit aria-label t("Close"); kein toastify, keine Klassen toast-error/.toast-close
  implication: Toast-Selektoren der Suite stammen aus dialogs <= 6 (toastify); App ruft showMessage korrekt

- timestamp: 2026-11-14T14:20Z
  checked: fileaction.spec.ts:92 "strict mode violation ... resolved to 2 elements" (#menu-xxx li und getByRole('menu', {name:'Actions'}) li)
  found: nach Escape bleibt das Menü der vorigen Zeile im DOM; startAction() ist seitenweit
  implication: Selektor muss auf das sichtbare, offene Menü begrenzt werden; sonst würde auch expectNoAction (TXT/Ordner) am alten Menü scheitern

- timestamp: 2026-11-14T14:25Z
  checked: review.spec.ts:306 waitFor(['cancelled']) -> Status-API 404; JobController::show, JobService::recheckJob, ReviewController::deletedOrUnavailable
  found: Status-API antwortet bei Recheck::Missing bewusst 404 (gelöscht und verboten ununterscheidbar); nur die Prüfseite zeigt dem Initiator cancelled(original_deleted) mit 200 (UI-SPEC Zeile 223); Listener auf BeforeNodeDeletedEvent setzt cancelled synchron
  implication: Testannahme falsch, Produkt entspricht UI-SPEC; Test muss die Seite (200 + Startzustand cancelled/original_deleted) statt der Status-API prüfen

- timestamp: 2026-11-14T14:30Z
  checked: review.spec.ts:276 "/index.php/core/preview?fileId=...": 404
  found: UI-SPEC Zeile 540 erlaubt für "erste Seite der Kopie": per WebDAV holen, im Container rendern oder Server-Vorschau. Nextcloud hat ohne OC\Preview\PDF (Imagick + Ghostscript) keinen PDF-Vorschauanbieter
  implication: fehlender Vorschauanbieter in der CI-Instanz, kein App-Fehler; deploy-harp.yml setup-php ohne imagick (Zeile 177), kein enabledPreviewProviders

- timestamp: 2026-11-14T14:40Z
  checked: Artefakt playwright-stable34-ubuntu-24.04-sqlite (1,07 GB; Entpacken brach bei "not enough space on the disk" ab, 107 von 110 test-results-Ordnern vorhanden, trace.zip danach gelöscht), error-context.md und test-failed-1.png
  found: (1) Papierkorb: Zelle "Restore Actions" mit button "Restore" vor button "Actions"; bob: "Shared by alice" vor "Actions"; Toast-Test en-w1280-light: Screenshot zeigt offene Freigabe-Seitenleiste, d. h. der erste Knopf war die Inline-Aktion "Teilen". openRowMenu klickte `[data-cy-files-list-row-actions] button` first() und traf Inline-Aktionen statt des Menüs (Papierkorb: "Restore" stellte die Datei sogar wieder her). (2) review "Warteschlange ..." en-w1280-light: Snapshot zeigt Status review, Warnkarte "PII Redaction is not ready", leeres status-Element: nur der letzte Fall "bereit-backend-nicht-bereit" scheitert, die 15 Fälle davor liefen durch. UI-SPEC Fläche 2 Aufbau: Statusbereich (4) nur für Statuszeile/Statuskarte, Warnkarte (5) und Platzhalterkarte (6) folgen ihm; im Zustand bereit ist der Bereich also leer. (3) Toasts: Snapshots zeigen "- alert: text ... button Schließen/Close/Fermer" (dialogs 8), also wird der Toast angezeigt, nur der Selektor passt nicht.
  implication: Menü-Selektor muss den NcActions-Auslöser (.action-item__menutoggle) treffen; Prüfung "Statusbereich nicht leer" gilt nicht für review; Toast-Selektor auf role + _toast_<typ>_ umstellen

- timestamp: 2026-11-14T14:45Z
  checked: Login-500 nur en-w375-light "Freigabe ohne Download" auf stable34 amd64; deploy-harp-logs-stable34-ubuntu-24.04-sqlite, nextcloud.log reqId jvjgBs9n9ofgJhusm1nk
  found: "SQLSTATE[HY000]: General error: 5 database is locked" in PublicKeyTokenProvider::invalidate beim POST /index.php/login; einziges "database is locked" im ganzen Log
  implication: einmaliger SQLite-Sperrkonflikt der Testinstanz, kein App-Pfad beteiligt; nicht behoben, beobachten

- timestamp: 2026-11-14T14:50Z
  checked: lokale Reproduktion davPut (Node-HTTP-Server + Playwright request)
  found: alter Weg sendet {"0":37,"1":80,...}, Buffer.from(bytes) sendet "%PDF-1.7\nnot a document\n"
  implication: Ursache und Fix belegt

- timestamp: 2026-11-14T14:55Z
  checked: echte @nextcloud/dialogs 8.0.0 per esbuild gebündelt, im Browser showMessage für success/info/warning/error, neue Helfer toast/expectToastKind/toastClose/closeToast dagegen, mit Negativkontrolle (jede falsche Art muss scheitern)
  found: alle vier Arten erkannt, falsche Arten scheitern, ein fremdes role=status-Element wird nicht mitgezählt
  implication: Toast-Selektoren gegen die echte Bibliothek belegt

- timestamp: 2026-11-14T15:00Z
  checked: Render-Skript für die Kopie (pymupdf aus stdin, PNG auf stdout) lokal mit backend/.venv und dem Fixture-PDF
  found: PNG-Signatur 89 50 4E 47, 33 KB
  implication: Skript lauffähig; im Container erst in CI belegbar

## Runde 3: Lauf 43600377522 (phase-01 = 8c387b3), Job-Timeout im Schritt "Playwright on the running instance"

Stand: upgrade 4/4 grün; deploy-harp 7/7 CANCELLED, Playwright-Schritt 13:39:35 bis 15:33:55 UTC, Job-Timeout 120 min.

Current Focus (Runde 3):
hypothesis: kein zu langer Umfang, sondern Hänger: Klicks ohne actionTimeout warten bis zum Test-Timeout (240 s); Auslöser Toast außerhalb des Sichtbereichs bei 375 px, Menü im Schließen, eine Start-Antwort ohne Frist
next_action: Fristen in Konfiguration und Helfern, closeToast/openRowMenu/clickStart begrenzen, tsc + --list, Backend-Gates

### Evidence Runde 3

- timestamp: 2026-11-14T16:20Z
  checked: gh run view --job 132463635913 --log (stable34 amd64 sqlite, einmal geladen), Dauern aller Testzeilen per Skript summiert
  found: 282 Zeilen bis zum Abbruch (Test 282 von 300), Summe 112,5 min; 17 Tests mit genau "(4.0m)" = 68 min; alle übrigen 212 bestandenen zusammen 43,3 min, längster bestandener Test 40 s (notification.spec.ts:55). Die 17: fileaction.spec.ts:168, :218, :251, :278 in en-w375-light, en-w375-dark, de-w375-light, fr-w375-light (16) plus :251 in en-w768-dark. Projekte 375 px je ca. 19,5 min, alle anderen 4,1 bis 8,2 min
  implication: Hänger, nicht Umfang. Ohne Hänger ca. 4,2 min je Projekt

- timestamp: 2026-11-14T16:30Z
  checked: Artefakt playwright-stable34-ubuntu-24.04-sqlite (diesmal 146 MB), error-context.md aller 23 Fehlordner, trace.zip
  found: (1) 16 Hänger bei 375 px an helpers.ts:710 "await toastClose(all.first()).click();" mit "Error: locator.click: Test timeout of 240000ms exceeded", Aufrufprotokoll "element is outside of the viewport" (über 20 Versuche), danach "element was detached from the DOM, retrying" (Erfolgs-Toast verschwindet von selbst, Klick wartet dann auf den nächsten Toast, der nie kommt). Bild de-w375-light__dateien__toast-als-naechstes.png: Toast beginnt bei ca. x=310 von 375, Text und Schließen-Knopf abgeschnitten. Trace: Container hat Klasse _toastContainer_navOpen_2666t_21 (dialogs 8.0.0, inset-inline-start: calc(var(--navigation-width) + var(--body-container-margin))), obwohl die Navigation aria-hidden (zu) ist. (2) en-w768-dark :251: "page.waitForResponse: Test timeout of 240000ms exceeded" in clickStart; Trace: Klick auf den Menüeintrag 0,1 s nach Menü sichtbar, kein POST auf /api/v1/jobs im Netzprotokoll (nur POST /login). (3) fileaction.spec.ts:77 in 5 Projekten (9 s): "strict mode violation ... resolved to 2 elements" an Zeile 95 (Schleife DOCX/ODT nach Escape); Snapshot am Ende zeigt nur ein Menü: das Menü der vorigen Zeile war im Schließen noch sichtbar. (4) review.spec.ts:315 de-w375-light: Login "Interner Serverfehler", nextcloud.log einziges "database is locked" beim POST /index.php/login (wie P8)
  implication: Ursache der Hänger: actionTimeout 0 (Standard) und waitForResponse ohne Frist, also wartet jeder unerfüllbare Klick bis 240 s. Toast bei 375 px außerhalb des Sichtbereichs ist ein echter UI-Befund (Bibliothek dialogs 8 rechnet die Navigationsbreite ein), kein Test-Fehler

- timestamp: 2026-11-14T16:50Z
  checked: lokale Probe (Wegwerf-Spec, headless Chromium 1243, danach gelöscht) gegen die neuen Helfer
  found: Toast im Bild geschlossen 0,5 s; Toast bei left 400 in 375 px scheitert nach 5,0 s mit "close button of the toast inside the viewport"; Toast, der während blockiertem Klick von selbst geht, kein Fehler (5,1 s); altes Menü sichtbar: openRowMenu scheitert mit "no other action menu open"; Escape mit 300 ms Schließ-Verzögerung, danach neues Menü ok. Gegenprobe alte Fassung (Klick ohne Frist): "Test timeout of 20000ms exceeded"
  implication: Hänger enden jetzt nach Sekunden mit Namen

### Resolution Runde 3

root_cause_runde3: H1) actionTimeout fehlte (Standard 0): ein unerfüllbarer Klick wartet bis zum Test-Timeout 240 s; ausgelöst durch H2) Toast-Container von @nextcloud/dialogs 8.0.0 trägt bei 375 px die Klasse navOpen und wird um --navigation-width verschoben, Schließen-Knopf außerhalb des Sichtbereichs (16 Hänger, echter UI-Befund); H3) waitForResponse ohne Frist, Klick 0,1 s nach Menüöffnung ohne POST (1 Hänger en-w768-dark, Ursache des fehlenden POST nicht geklärt); H4) openRowMenu nahm das noch schließende Menü der vorigen Zeile mit (strict mode, 5 Projekte); H5) SQLite "database is locked" beim Login wieder einmal (P8)
fix_runde3: Commit 3e1f300: actionTimeout 15 s, navigationTimeout 30 s, globalTimeout 75 min; closeToast begrenzt mit toBeInViewport-Prüfung; openRowMenu/closeRowMenu mit "kein anderes Menü offen" und "genau ein Menü"; clickStart klickt menuitem, Antwort 30 s; recheck in admin.spec 30 s. H2 bleibt offen (Owner-Frage), die 375-px-Toast-Tests scheitern weiter, aber nach ca. 5 s statt 240 s
verification_runde3: tsc grün, --list 372/300, Backend-Gates grün (493 passed, 3 skipped; ruff, format, pyright 0, vulture), lokale Probe wie oben

## Runde 3b: Owner-Entscheide 14.11. (H2 in der App beheben, SQLite-Lock jetzt angehen, Push erst zusammen)

### Evidence Runde 3b

- timestamp: 2026-11-14T17:10Z
  checked: npm view @nextcloud/dialogs time/dist-tags
  found: latest 8.0.0 (26.10.2026), keine neuere Version
  implication: kein Upgrade möglich, eigene Korrektur nötig

- timestamp: 2026-11-14T17:15Z
  checked: dialogs 8.0.0 dist/chunks/toast-*.js ToastContainer onMounted; Trace en-w375-light (erneut geladen) nach app-navigation-Klassen
  found: onMounted: navOpen = !navEl.classList.contains("app-navigation--closed"); Dateien in NC34 rendert @nextcloud/vue 8 mit "app-navigation--close" (6 Treffer) und "app-navigation--legacy", nie "--closed"; @nextcloud/vue 9.14.1 nutzt "app-navigation--closed"
  implication: Bibliothek hält die geschlossene NC34-Navigation für offen, verschiebt um --navigation-width

- timestamp: 2026-11-14T17:25Z
  checked: Browser-Probe, echte dialogs 8.0.0 per esbuild gebündelt, NC-Variablen (--navigation-width 300px), Navigation mit Klasse app-navigation--close
  found: ohne Fix 375 px toastX 316, Schließen-Knopf außerhalb; mit css/files.css toastX 16, rechts 367, Knopf im Bild und klickbar (auch Fehler-Toast); 768 px am Rand (x 16); 1280 px offene Navigation unverändert x 316; Kontrolle mit "--closed" ohne Fix: kein navOpen, x 16
  implication: Ursache und Fix belegt

- timestamp: 2026-11-14T17:40Z
  checked: deploy-harp-logs stable34 sqlite nextcloud.log um 15:03:46; gh api server stable34 User/Session.php und DB/ConnectionFactory.php; deploy-harp.yml; runner.py; JobMapper::claimNext
  found: Sperre im POST /index.php/login (Beginn 15:03:45, Fehler 15:03:46), Trace Session::createSessionToken -> atomic() -> invalidateToken -> DELETE; in derselben Sekunde POST queue/claim. Server: sqlite.journal_mode Standard WAL (ConnectionFactory Zeile 207). Workflow: NEXTCLOUD_WORKERS=8 composer run serve. Backend: Claim-Takt 1 bis 10 s (IDLE_MIN/MAX_SECONDS), jede Runde takeSlot+freeSlot = zwei UPDATEs, auch bei leerer Schlange
  implication: zwei parallele Schreiber auf derselben SQLite-Datei; Fehler nach höchstens etwa 1 s, also nicht nach dem Busy-Timeout von PDO (Standard 60 s), sondern SQLites sofortiges BUSY bei Schreibkonflikt einer Transaktion (Schluss aus Zeiten, nicht im Quelltext von SQLite nachgestellt)

### Resolution Runde 3b

fix_3b_toast: Commit d099b2d: php/css/files.css (unter 1024 px --navigation-width: 0px nur am Toast-Container, Selektor über die DOM-Struktur ul.hidden-visually[aria-live=polite] + div.hidden-visually[aria-live=assertive] + div, keine gehashten Klassen), geladen im LoadFilesScriptsListener; Gate test_ui_assets.py: Marker TOAST_DOM_VERIFIED_WITH muss gleich der dialogs-Version in package.json und Lock sein, mit Selbsttest
fix_3b_sqlite: Commit 7225e2d: submitLogin wiederholt genau einmal, nur bei DB_KIND=sqlite, Antwort 500 und Sperr-Eintrag für POST /login der letzten Minute in nextcloud.log; Anmerkung "sqlite-lock" im Report. MariaDB unverändert. Nicht gewählt: NEXTCLOUD_WORKERS=1 (serialisiert Browser, ExApp und HaRP), Kerncode (BEGIN IMMEDIATE) nicht änderbar, App-Claim nicht verbogen
verification_3b: Browser-Probe Toast wie oben; Login-Probe (page.route, gefälschtes Log): mit Sperr-Eintrag 2 POSTs und Anmerkung; ohne Eintrag oder Sperre an anderer URL 1 POST und Fehler; ohne 500 1 POST; DB_KIND=mariadb kein zweiter Versuch. tsc grün, 372/300, Backend 495 passed, 3 skipped, ruff, format, pyright 0, vulture

## Runde 3c: Owner 14.11. "Claim-Fix jetzt in der App"

fix_3c_claim: RED ad87843 (QueueMapperTest: leerer Claim lässt abgelaufene Slot-Zeile unverändert, legt auf frischer Instanz keine an, danach normale Einzelvergabe; QueueControllerTest: leere Claims legen keine Slot-Zeile an; Regel 21 test_php_gates.py mit Selbsttest, RED-Befund: claimNext ensureSlot( und takeSlot( vor der Prüfung, Route ensureSlot(). GREEN 01b1966: claimNext prüft nach claimPurge lesend nextCandidate(), nur dann ensureSlot/takeSlot/Vergabe; Route ohne ensureSlot. Regel 21 grün, Backend 497 passed, 3 skipped; phpunit erst in CI (lokal kein PHP)
entscheid_login_neuversuch: BEHALTEN (7225e2d). Begründung: Der leere Claim war der im Log von 15:03:46 belegte Gegenschreiber (Backoff 2, 4 s, Schlange leer), er schreibt jetzt nicht mehr. Andere Schreiber auf derselben SQLite-Datei bleiben aber, während Aufträge laufen, und die Suite startet in fast jedem Projekt echte Aufträge neben Logins: progress (extendLease + update, je Seite), Herzschlag alle 30 s (HEARTBEAT_SECONDS), ack, Claims mit Kandidat, dazu Schreibzugriffe des Kerns selbst. Die Ursache ist also verkleinert, nicht weg. Der Neuversuch greift nur bei belegter Sperre und steht im Report
restbefund: SQLite-Beine können bei Login neben laufenden Aufträgen weiter einmal "database is locked" sehen (Kern: Session::createSessionToken in atomic()); erwartete Häufigkeit nach dem Claim-Fix geringer, im nächsten Lauf an den Anmerkungen "sqlite-lock" zählen. Wenn sie in zwei Läufen null bleibt, kann der Neuversuch raus

## Runde 4: Lauf 43615560742 (HEAD 01b1966) rot

### Evidence Runde 4

- timestamp: 2026-11-14T19:00Z
  checked: Trace trace35/7-trace.network, logs35/logs/php-server.log, node_modules/playwright-core/types/types.d.ts (Playwright 1.65.0) zu page.route
  found: im Netzprotokoll der Seite kein POST /apps/pii_redaction/api/v1/jobs, aber vorher GET /index.php/apps/files/preview-service-worker.js; php-server.log 16:33:55 "[201]: POST /index.php/apps/pii_redaction/api/v1/jobs" (echter Start mit der ursprünglichen fileId, der gefälschte Body hätte 404/415 ergeben). Doku: "page.route will not intercept requests intercepted by Service Worker ... We recommend disabling Service Workers when using request interception by setting serviceWorkers to 'block'". playwright/lib/index.js: die Option gilt nur für den Fixture-Kontext, browser.newContext() von Hand erbt sie nicht
  implication: Fehler 1 bestätigt: der Files-Service-Worker übernimmt die Seite je nach Timing, dann sehen page.route und waitForResponse den Start nicht

- timestamp: 2026-11-14T19:10Z
  checked: logs33/logs und logs35/logs, alle Treffer der Testnamen nach dem bisherigen Filter
  found: je Bein genau 6 Zeilen in php-server.log und nextcloud.log, alle Sabre NotFound "File with name P could not be located": 1x GET carol /Akten/Gesperrt/Bescheid 2026-114.pdf (ci/seed.sh, ACL-Negativprobe, gewollt), 5x PROPFIND /pw-base-<user>/Bescheid 2026-114.pdf (baseJob() fragt die noch fehlende Datei ab). In php-server.log steht direkt danach dieselbe pid mit "[404]: <METHODE> /remote.php/dav/files/<user>/<P url-kodiert>". Sabre nennt bei fehlendem Elternordner nur den Ordner (z. B. DELETE .../menu/Unterordner meldet /pw-de-w375-light/menu)
  implication: Fehler 2: keine App-Zeile, nur Kern-Ausnahmen zu Test-404, sichtbar seit loglevel 1

- timestamp: 2026-11-14T19:40Z
  checked: Nachspiel des neuen Filters auf den vollen Logs beider Beine (Skript im Scratchpad, Zählung unabhängig per grep -F)
  found: danach 0 Treffer für alle vier Namen in php-server und nextcloud.log beider Beine; je Bein 189 NotFound-Zeilen entfernt (alle zu eigener 404 desselben Prozesses auf genau P), NotFound mit anderem P als die 404-URL (Elternordner fehlt) bleiben stehen
  implication: Filter wirkt eng genug

- timestamp: 2026-11-14T19:50Z
  checked: sqlite-lock in diesem Lauf: eingebetteter HTML-Report pw35 (300 Tests, 250/1/49, sqlite-Bein stable35), "database is locked" in logs33 (stable33 x64 sqlite) und logs35 (stable35 mariadb), harp4.log (Playwright-Schritte aller sqlite-Beine)
  found: 0 Anmerkungen sqlite-lock im Report, 0 "database is locked" in allen Logs; harp4.log 0 Treffer (der list-Reporter druckt Anmerkungen aber nicht, für die übrigen vier sqlite-Beine also kein voller Beleg)
  implication: erster Lauf ohne Treffer soweit sichtbar; Login-Neuversuch 7225e2d bleibt (Regel: zwei Läufe ohne Treffer)

### Resolution Runde 4

root_cause_runde4: F1) Der Service Worker der Files-App (preview-service-worker.js, NC 33+) übernimmt die Seite je nach Timing; Anfragen über ihn umgehen page.route und die Antwort-Ereignisse der Seite, daher ging der echte Start durch und waitForResponse lief in die 30 s. F2) loglevel 1 schreibt bei jeder WebDAV-404 die Kern-Ausnahme Sabre NotFound mit dem angefragten Pfad; baseJob() fragte die fehlende Testdatei direkt ab, ci/seed.sh fragt sie als carol absichtlich ab; der Namensfilter von ci/canary.sh nahm nur Anfragezeilen heraus
fix_runde4: F1) playwright.config.ts use.serviceWorkers 'block' (alle Projekte), dazu in den zwei von Hand geöffneten Kontexten (admin.spec.ts, fileaction.spec.ts öffentliche Freigabe). Alle page.route-Stellen (fileaction START_ROUTE x3, admin STATE_ROUTE x2, helpers forgeState/forgeStatus, review page/1) laufen auf dem Fixture-Kontext und sind damit mit abgedeckt. F2a) helpers.ts davFind(): PROPFIND Depth 1 auf den Ordner, baseJob() nutzt es, eine Lücke ist nur noch eine 404 auf den Ordnerpfad. F2b) ci/names_filter.py statt der Inline-Filter in canary.sh: nimmt eine Sabre-NotFound-Zeile nur heraus, wenn sie zur eigenen WebDAV-404 auf genau denselben Pfad gehört (php: nächste Zugriffszeile derselben pid; nextcloud.log: url derselben Eintragung, message "Uncaught exception"); gezählt und ausgegeben. Für die ACL-Probe in seed.sh nötig (die Datei selbst abzufragen ist der ehrliche Beweis). Selbsttest backend/tests/test_ci_names_filter.py mit echten Zeilen aus logs33 (backend/tests/fixtures/names_filter/)
verification_runde4: Selbsttest 8 passed (Positivkontrolle Fixture trägt den Namen, NotFound zur Test-404 fällt, App-Zeile mit Name bleibt, NotFound ohne 404 / mit 207 / andere pid / anderer Pfad bleibt); Nachspiel auf vollen Logs 0 Treffer; tsc grün; playwright --list 372 Tests vorher und nachher; ruff, format, pyright 0, vulture, shellcheck 0.11.0 auf canary.sh grün. Wirkung von F1 und F2 im Lauf erst in der CI
files_changed_runde4: [ci/playwright/playwright.config.ts, ci/playwright/admin.spec.ts, ci/playwright/fileaction.spec.ts, ci/playwright/helpers.ts, ci/canary.sh, ci/names_filter.py, backend/tests/test_ci_names_filter.py, backend/tests/fixtures/names_filter/php-server.log, backend/tests/fixtures/names_filter/nextcloud.log]

## Runde 5: Push 5 (f1df648), Python gates 43624117696 und Deploy through HaRP 43624117588

Stand: Playwright auf allen 7 deploy-Beinen grün, Namensprüfung ohne Treffer. Drei Restfehler.

### Evidence Runde 5

- timestamp: 2026-11-14T20:30Z
  checked: uvx --from shellcheck-py==0.9.0.6 und shellcheck-py (0.11.0) shellcheck -x ci/*.sh
  found: 0.9.0 meldet SC2015 (info) canary.sh:200, 0.11.0 nichts. Changelog 0.11.0: SC2015 nicht mehr, wenn B ein Test ist. Runde 4 hatte canary.sh nur mit 0.11.0 geprüft; die CI nahm das apt-Paket des Runners (0.9.0)
  implication: Versionsdrift lokal/CI, kein Info-Level-Filter

- timestamp: 2026-11-14T20:40Z
  checked: Artefakte deploy-harp-logs stable34 sqlite und stable35 mariadb, exapp.log und php-server.log um Drift 7
  found: stable34: Handshake 412 um 19:04:09, :24, :39, :54, 19:05:09 (15-s-Takt von companion.run_periodic, Zustand unknown nach dem vorigen Drift), 19:05:16 Handshake 200 (/status, ok), 19:05:18 leerer Claim 200 (vor der Pause), 19:05:19 Start 201, 19:05:24 Handshake 404 (genau 15 s nach 19:05:09) = companion missing, danach kein Claim mehr. stable35 mariadb gleich: 412 um 19:07:38, ok 19:07:49, 404 um 19:07:53. Kein "claim refused" seit since, weil die Handshake-Runde vor dem nächsten Claim kam
  implication: Timing der Testannahme, kein App-Fehler und kein Zusammenhang mit dem Claim-Fix 01b1966 (der letzte Claim vor der Pause war 200, der entscheidende Aufruf ist der Handshake). Produktverhalten richtig: missing binnen Sekunden, danach kein Claim. Claim-Weg (404 -> Handshake sofort) belegt tests/test_runner.py::test_a_gone_queue_route_asks_the_handshake_at_once_and_claims_no_more

- timestamp: 2026-11-14T20:50Z
  checked: Artefakt deploy-harp-logs stable33 arm sqlite, nextcloud.log; server stable33 lib/private/Log/Rotate.php, lib/public/Log/RotationTrait.php
  found: erste Zeile OC\Log\Rotate 19:05:07 "was over 104857600 bytes, moved to ...", nur 6678 Zeilen, App-Zeilen nur 2x "publishing failed" (Stufe 3), keine Stufe-1-Zeile der App. Größter Treiber 13324x "Error during app loading: Could not find path for viewer" (Stufe 1, auf stable34 38598x). RotationTrait: Rotation nur bei maxSize > 0
  implication: Info-Zeilen der App lagen in nextcloud.log.1. Nicht nur die Positivkontrolle, auch der Kanarien- und Namensscan sah den rotierten Teil nicht; Zufall, ob die stündliche Rotate-Aufgabe nach 100 MiB lief (stable35 mariadb 119 MB ohne Rotation)

- timestamp: 2026-11-14T20:55Z
  checked: "database is locked" in nextcloud.log und php-server.log der drei geladenen Beine
  found: 0/0 auf stable34 x64 sqlite, stable33 arm sqlite (nur der Teil nach der Rotation), stable35 mariadb
  implication: sqlite-lock-Anmerkungen: für stable34 x64 sqlite belegt null (der Neuversuch greift nur bei einem Sperr-Eintrag im Log), stable33 arm nur teilweise, übrige sqlite-Beine nicht belegt (Playwright-Reports nicht geladen)

### Resolution Runde 5

root_cause_runde5: R1) shellcheck-Versionsdrift (CI 0.9.0, lokal 0.11.0; 0.11.0 unterdrückt SC2015 bei Test als B). R2) Drift 7: Positivkontrolle verlangte den Claim-Weg, aber die Handshake-Runde im 15-s-Takt bemerkte die fehlende PHP-App zuerst. R3) nextcloud.log wurde bei loglevel 1 über 100 MiB rotiert, App-Zeilen in nextcloud.log.1
fix_runde5: 2c21e04 python.yml beide shellcheck-Schritte uvx --from shellcheck-py==0.9.0.6 (lokal derselbe Befehl), canary.sh if-Form. 3fd42de Drift 7: refused-Zahl darf 0 sein, "kein Claim danach" zusätzlich im PHP-Server-Log (claim-Route-Zeilen unverändert nach 25 s), Positivkontrolle dort mindestens eine Claim-Zeile; Kommentar nennt beide Wege. 7df11e2 deploy-harp.yml log_rotate_size 0, canary.sh verlangt 0 und scheitert bei vorhandenem nextcloud.log.1
verification_runde5: shellcheck 0.9.0 und 0.11.0 auf ci/*.sh, Image-Skripten und dem Drift-7-Block grün; actionlint grün; Nachspiel Drift 7 auf beiden roten Logs: 1006 bzw. 1014 Claim-Zeilen, keine nach dem 404; ruff, format, pyright latest 0, vulture, pytest 505 passed 3 skipped, tsc grün. Wirkung im Lauf erst in CI
offen: Login-Neuversuch 7225e2d bleibt (Lauf 4 und 5 ohne belegten Treffer, aber nicht auf allen sqlite-Beinen belegt)

## Resolution

root_cause_runde2: P1) davPut lädt reine Uint8Array als JSON hoch (notification job_failed); P2) Toast-Selektoren aus der toastify-Zeit, App bündelt dialogs 8 (4 Toast-Tests, Teil von "Freigabe ohne Download"); P3) openRowMenu klickt erste Inline-Aktion statt Menüauslöser (Papierkorb, bob, 1280-px-Projekte); P4) startAction seitenweit, geschlossenes Menü bleibt im DOM (strict mode); P5) Testannahme "Statusbereich nie leer" falsch für bereit+Backend nicht bereit; P6) Testannahme Status-API zeigt cancelled, sie antwortet bei gelöschter Datei 404 (by design); P7) /core/preview ohne PDF-Anbieter 404; P8) einmal SQLite "database is locked" beim Login (Flake)
fix_runde2: siehe Commit; P1 rawBody/Buffer; P2 role + _toast_<typ>_ + Schließen-Knopf per Rolle; P3 .action-item__menutoggle; P4 filter({visible:true}); P5 review-Fall: Bereich leer + Warnkarte sichtbar; P6 Status-API 404 + Seite per Poll 200 + Startzustand cancelled/original_deleted; P7 Kopie per WebDAV, Seite 1 im Backend-Container mit pymupdf gerendert (UI-SPEC Zeile 540); P8 kein Fix
verification_runde2: tsc grün, playwright --list 300 Tests mit CI-Filter, Backend-Gates grün; P1 und P2 lokal gegen echte Bibliothek/Playwright belegt; P3 bis P7 erst im CI-Lauf
root_cause: A) shellcheck 0.9.0 meldet indirekt genutzte Variablen und A && B || C; B) notifications ab stable34 braucht composer install; C) sqlite_file bildet die Default-Logik der ConnectionFactory nicht nach
fix: A) seed.sh schreibt ids über record_id ohne Indirektion, if-Form in lib.sh/stale.sh; B) composer install in apps/notifications in beiden Jobs, mit Prüfung vendor/autoload.php; C) sqlite_file mit --default-value wie ConnectionFactory
verification: A lokal shellcheck 0.9.0 und 0.11.0 grün; B und C erst im CI-Lauf
files_changed: [ci/seed.sh, ci/lib.sh, ci/stale.sh, .github/workflows/deploy-harp.yml]
