---
status: diagnosed
trigger: "PII Push 9 (db5b6c0), Run 43681966899: 2/7 Legs rot (stable33 arm sqlite Job 132714316788, stable35 x64 sqlite Job 132714316792), je exakt 1 Test [de-w375-light] notification.spec.ts:55; davFreshFolder MKCOL -> HTTP 503 'database is locked'"
created: 2026-11-15T12:00:00Z
updated: 2026-11-15T13:00:00Z
---

## Current Focus

hypothesis: BESTAETIGT. Der 503 kommt NICHT aus dem MKCOL-Filecache-Pfad, sondern aus der WebDAV-Basic-Auth des Core: Session::createSessionToken -> atomic() (deferred Transaktion) -> PublicKeyTokenProvider::invalidateToken macht SELECT (getToken) und DANN DELETE (invalidate) auf oc_authtoken. In SQLite WAL scheitert das Read->Write-Upgrade sofort mit SQLITE_BUSY, wenn ein anderer Writer seit dem Snapshot committet hat; der busy handler wird dabei nicht konsultiert (PDO-Default 60 s wirkungslos). Parallele Writer: unser Backend (queue/claim, queue/135/ack, kurze Autocommit-UPDATEs).
test: abgeschlossen (Logbelege beider Legs + stable33/stable35-Quellcode + PDO-Default verifiziert)
expecting: -
next_action: Owner-Entscheid ueber Optionen (Empfehlung: b2 Harness-Kontext-Wiederverwendung + d Upstream-Entwurf; Lauf neu anstossen)

## Symptoms

expected: "MKCOL /remote.php/dav/files/elke/pw-de-w375-light/notify liefert 201/405 (Helper davFreshFolder, ci/playwright/helpers.ts:296-305, aufgerufen von notification.spec.ts:80)"
actual: "HTTP 503 Sabre ServiceUnavailable; nextcloud.log: SQLSTATE[HY000]: General error: 5 database is locked (DbalException) im Core-Auth-Pfad"
errors: "Sabre\\DAV\\Exception\\ServiceUnavailable <- OC\\DB\\Exceptions\\DbalException <- SQLSTATE[HY000] General error: 5 database is locked"
reproduction: "CI Run 43681966899, beide sqlite-Legs mit hoechster Dichte; beidesmal derselbe Test, dasselbe Fenster (Backend ackt Job 135 in derselben Sekunde)"
started: "Push 9; strukturell identisch mit Vorfall 1+2 (Login-Sperre, Laeufe 43590559351/43600377522)"

## Eliminated

- hypothesis: "publishing failed / fclose-Problem aus Push 8 besteht weiter"
  evidence: "0 Treffer 'publishing failed' in s35-Logs, Fix db5b6c0 wirkt"
  timestamp: 2026-11-15
- hypothesis: "Unser App-Code (JobService/RetriedTransaction) ist beteiligt"
  evidence: "0 Treffer 'trying again'; Stacktrace enthaelt ausschliesslich Core-Klassen (Auth/Token/Session); unsere Requests antworteten 200"
  timestamp: 2026-11-15
- hypothesis: "Lock trifft den MKCOL-Filecache-Write (Directory::createDirectory)"
  evidence: "Trace zeigt Sabre Auth Plugin beforeMethod -> logClientIn -> createSessionToken; MKCOL kam nie bis zum Filesystem"
  timestamp: 2026-11-15
- hypothesis: "busy_timeout via dbdriveroptions wuerde helfen (Option a)"
  evidence: "ConnectionFactory.php:211-213 reicht dbdriveroptions zwar auch fuer sqlite durch, ABER: PDO-sqlite setzt per Default bereits busy_timeout=60s (php-src sqlite_driver.c, PDO::ATTR_TIMEOUT; Korrektur zur Vorfall-3-Notiz, die 0 annahm). Beide 503 kamen in ~1s -> busy handler wurde nicht konsultiert, konsistent mit SQLITE_BUSY beim Snapshot-Upgrade (Read vor Write in deferred Transaktion). Timeout-Erhoehung aendert daran nichts."
  timestamp: 2026-11-15

## Evidence

- timestamp: 06:24:20Z (stable35)
  checked: "s35/logs/nextcloud.log Zeile 31721 (reqId 6f3yRSCuS0gv3FLUrwj8), 31722/31723 Folgezeilen; nur dieses eine Lock-Ereignis im ganzen Leg (3 grep-Treffer = 1 Request)"
  found: "MKCOL user elke, DbalException 'database is locked'. Trace: PublicKeyTokenMapper.php:35 executeStatement (DELETE) <- PublicKeyTokenProvider.php:256 invalidate <- Manager.php:195 <- Session.php:664 (closure) <- TTransactional.php:46 atomic <- Session.php:663 <- createSessionToken <- Session.php:465 logClientIn <- dav/Connector/Sabre/Auth.php:89 validateUserPass <- Sabre Auth Plugin beforeMethod"
  implication: "Gesperrte Query = DELETE FROM oc_authtoken, innerhalb der deferred atomic()-Transaktion der Session-Token-Erzeugung; Auth schlug fehl, nicht der Ordner-Write"
- timestamp: 06:24:19-20Z (stable35)
  checked: "s35/logs/php-server.log Zeilen 183735-183758"
  found: "MKCOL accepted 06:24:19 (Port 45592), queue/claim [200] 06:24:20 (45606, ueberlappend), MKCOL [503] 06:24:20, queue/135/ack [200] 06:24:20. 503 nach max. ~1,5 s, kein 60s-Warten"
  implication: "Paralleler Commit eines Writers (claim-UPDATE) im Fenster zwischen Snapshot (SELECT getToken) und Write-Upgrade (DELETE); busy handler nicht gefragt"
- timestamp: 06:25:05Z (stable33 arm)
  checked: "arm33/logs/nextcloud.log Zeile 88800, php-server.log Zeilen 221177/221180/221192"
  found: "Identischer Stack (PublicKeyTokenProvider.php:280 -> Mapper:34, Session.php:663/664, TTransactional.php:45), identisches Fenster: claim [200] 06:25:05, MKCOL [503] 06:25:05, queue/135/ack [200] 06:25:05. Wieder Job 135"
  implication: "Zwei unabhaengige Instanzen, gleiche Mechanik; Kollisionsfenster ist deterministisch im Testablauf (Backend verarbeitet den stale-Job genau dann, wenn der Test den copy-Ordner anlegt, notification.spec.ts:74-80), deshalb zweimal exakt derselbe Test"
- timestamp: 2026-11-15
  checked: "stable35-Quellcode (raw): lib/private/User/Session.php:646-673, lib/private/Authentication/Token/PublicKeyTokenProvider.php:249-262, PublicKeyTokenMapper.php:29-36; stable33: PublicKeyTokenProvider::invalidateToken identisch"
  found: "createSessionToken: atomic(fn: invalidateToken + generateToken). invalidateToken: ZUERST mapper->getToken (SELECT, Z.253), DANN mapper->invalidate (DELETE, Z.256/257). atomic = TTransactional::beginTransaction (deferred BEGIN)"
  implication: "Belegtes Read->Write-Upgrade in deferred SQLite-Transaktion = exakt der Pfad, bei dem SQLite den busy handler konstruktionsbedingt nicht aufruft (gleiche Mechanik wie Vorfall 3 in unserem JobService::start, dort per RetriedTransaction geloest). Im Core gibt es keinen Retry"
- timestamp: 2026-11-15
  checked: "ci/playwright/helpers.ts:199-214 (api/withApi), 288-305 (davDelete/davFreshFolder)"
  found: "api() erzeugt PRO AUFRUF einen frischen APIRequestContext mit httpCredentials send 'always', ohne Cookie-Wiederverwendung. Jeder DAV-Helper-Aufruf = kompletter Basic-Auth-Login = createSessionToken = 1 SELECT + 2 DELETEs + 1 INSERT auf oc_authtoken"
  implication: "Der Harness erzeugt die Schreiblast auf oc_authtoken selbst und vervielfacht das Kollisionsfenster; echte Clients (Desktop, Browser) halten Sessions"
- timestamp: 2026-11-15
  checked: "Commits 7225e2d (Login-Neuversuch im Harness) und ee99de1 (Revert, 'eine Sperre soll wieder sichtbar scheitern')"
  found: "Vorfall 1+2 = exakt dieselbe Core-Stelle (PublicKeyTokenMapper::invalidate in createSessionToken), damals beim POST /login; Revert erfolgte, weil nach dem Claim-Fix 01b1966 zwei Laeufe sauber waren"
  implication: "Vierter Lock-Vorfall insgesamt, dritter an dieser Core-Stelle; der Claim-Fix hat die Frequenz gesenkt, nicht die Mechanik beseitigt"

## Resolution

root_cause: >
  Nextcloud-Core (stable33 UND stable35): OC\User\Session::createSessionToken wickelt
  invalidateToken + generateToken in TTransactional::atomic (deferred BEGIN).
  PublicKeyTokenProvider::invalidateToken liest zuerst (mapper->getToken, SELECT) und loescht
  dann (mapper->invalidate, DELETE auf oc_authtoken). In SQLite (journal_mode WAL,
  ConnectionFactory.php:208) schlaegt das Upgrade der Lese- auf eine Schreibtransaktion sofort
  mit SQLITE_BUSY fehl, wenn ein anderer Writer seit dem Snapshot committet hat; der
  busy handler wird dabei nicht konsultiert, der PDO-Default busy_timeout=60s ist wirkungslos
  (beide 503 kamen in ~1 s). Paralleler Writer war das legitime Backend-Polling
  (queue/claim-UPDATE, queue/135/ack), das in derselben Sekunde committete. Kein Retry im
  Core -> DbalException -> Sabre 503 -> Helper-Erwartung [201,405] rot. Jeder davFreshFolder-
  Aufruf loest einen VOLLEN Basic-Auth-Login aus, weil api() (helpers.ts:202-208) pro Aufruf
  einen frischen APIRequestContext ohne Session-Wiederverwendung baut; das Fenster ist im
  Testablauf deterministisch (Backend ackt den stale-Job, waehrend der Test den copy-Ordner
  anlegt), daher zweimal exakt derselbe Test.
fix: "offen, Owner-Entscheid (Optionen unten)"
verification: ""
files_changed: []

## Einordnung

- KEIN Produktfehler unserer App: kein App-Code im Stack; unsere Writes sind kurze
  Autocommit-Statements und antworteten 200.
- Core-Robustheitsproblem (real): Jeder Basic-Auth-Login (WebDAV, OCS, Login-Formular) auf
  einer SQLite-Instanz kann bei parallelem Writer hart mit 500/503 scheitern. Trifft echte
  Selfhoster (Zielgruppe nutzt SQLite), wenn auch selten.
- CI-Lastartefakt (verstaerkend): Harness loggt sich pro Helper-Aufruf neu ein und erzeugt
  die oc_authtoken-Schreiblast selbst; Playwright-Worker + Backend-Polling + Cron auf einer
  SQLite-Datei ist dichter als reale Nutzung.

## Optionen fuer den Owner

- (a) busy_timeout/PDO::ATTR_TIMEOUT via config.php dbdriveroptions: ABGELEHNT.
  Wuerde durchgereicht (ConnectionFactory.php:211-213), aber Default ist bereits 60 s und der
  belegte Pfad (Read->Write-Upgrade in deferred Transaktion) fragt den busy handler nicht.
  Beide 503 in ~1 s beweisen das empirisch. Wirkt nicht.
- (b1) Retry im Helper bei 503 (nur DAV-Vorbereitung, nur sqlite, mit Report-Annotation):
  wirksam und eng begrenzt. Abgrenzung zur Owner-Linie 'sichtbar scheitern' (ee99de1): dort
  ging es um den Login-Neuversuch; hier ist es reine Test-VORBEREITUNG an einem Core-Pfad,
  den weder Produkt noch Test prueft; Testerwartungen bleiben unveraendert. Trotzdem: versteckt
  das Core-Symptom im CI.
- (b2) EMPFEHLUNG: Harness-Ursache beheben statt Symptom wiederholen: einen DAV-Kontext pro
  User und Test wiederverwenden (APIRequestContext haelt Session-Cookies; Core ueberspringt
  createSessionToken bei bestehender Session -> die oc_authtoken-Writes und damit das
  Kollisionsfenster entfallen fast vollstaendig). Randbedingung CSRF: nur fuer remote.php-
  (DAV-)Helfer; index.php-App-Routen weiter mit frischem Context ohne Cookie (CSRF-Skip,
  Kommentar helpers.ts:199-201). Kein Retry, keine Erwartung abgeschwaecht, naeher am echten
  Clientverhalten. Restrisiko: der erste Login je Kontext kann weiterhin (selten) kollidieren.
- (c) Als seltenen CI-Flake dokumentieren und Lauf wiederholen: fuer Push 9 ohnehin noetig
  (kein Code-Fehler); als Dauerloesung teuer (vierter Vorfall) und behebt nichts.
- (d) ZUSAETZLICH EMPFOHLEN: Upstream-Meldung an nextcloud/server (Owner postet, AI_POLICY).
  Entwurf unten. Der eigentliche Produkt-Fix liegt im Core (Retry um atomic() oder getToken
  aus der Schreibtransaktion ziehen / BEGIN-IMMEDIATE-Semantik), analog zu unserem
  RetriedTransaction-Muster aus Vorfall 3.
- Geprueft und verworfen: App-seitige Entlastung (Claim-Polling drosseln): claim/ack sind
  Kernfunktion, Writes bereits minimal; wuerde echte Funktion fuer einen Core-Flake opfern.

## Upstream-Entwurf (NICHT posten, Owner postet)

Titel: SQLite: Basic Auth login fails with "database is locked" (503) - token invalidation
reads before writing inside a deferred transaction, busy_timeout cannot apply

Body:
On SQLite instances (journal_mode WAL, the default), a WebDAV request with Basic Auth can
fail hard with 503 when another connection writes concurrently. Observed on 33.0.x and
35.0.3 (CI, PHP 8.3), identical stack on both:

SQLSTATE[HY000]: General error: 5 database is locked
PublicKeyTokenMapper::invalidate (DELETE FROM oc_authtoken)
<- PublicKeyTokenProvider::invalidateToken
<- OC\User\Session::createSessionToken (TTransactional::atomic)
<- OCA\DAV\Connector\Sabre\Auth::validateUserPass -> Sabre ServiceUnavailable (503)

Analysis: createSessionToken wraps invalidateToken + generateToken in atomic(), which opens
a deferred transaction. invalidateToken first SELECTs the token (mapper->getToken) and then
DELETEs it. In WAL mode, upgrading a read snapshot to a write fails immediately with
SQLITE_BUSY when another connection committed since the snapshot was taken; SQLite does not
consult the busy handler in this case, so PDO's default 60 s busy timeout (and any
dbdriveroptions timeout) cannot help. The error reached the client within about one second
while a concurrent request committed a small UPDATE on an app table.

Suggestion: retry the whole atomic() block on Doctrine RetryableException (like other
retry-on-lock spots), or avoid the read-before-write by moving mapper->getToken out of the
write transaction so the first statement in the transaction is the write.

## Belegzeilen (Kurzliste)

- s35/logs/nextcloud.log:31721 (Exception + Trace), 31722-31723 (Sabre-Wrap)
- s35/logs/php-server.log:183741-183752 (claim 200 / MKCOL 503 / ack 200, 06:24:19-20)
- arm33/logs/nextcloud.log:88800; arm33/logs/php-server.log:221177,221180,221192 (06:25:05)
- stable35: Session.php:646-673; PublicKeyTokenProvider.php:249-262; PublicKeyTokenMapper.php:29-36;
  ConnectionFactory.php:208,211-213. stable33: invalidateToken identisch (Provider Z.272-285)
- ci/playwright/helpers.ts:199-214 (frischer Basic-Auth-Kontext je Aufruf), 296-305 (davFreshFolder)
- Commits 7225e2d / ee99de1 (Login-Retry + Revert), 8dd8d64 (RetriedTransaction, Vorfall 3)
- PDO-sqlite-Default busy_timeout 60 s: php-src ext/pdo_sqlite/sqlite_driver.c, bestaetigt via
  externals.io/message/47253 und php.net-Doku (PDO::ATTR_TIMEOUT)
