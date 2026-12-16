### Bug description

On SQLite instances (journal_mode WAL, the default), a request with Basic Auth (WebDAV, OCS, login) can fail hard with 500/503 when another connection writes concurrently. Observed on 33.0.x and 35.0.3 (CI, PHP 8.3), identical stack on both:

```
SQLSTATE[HY000]: General error: 5 database is locked
PublicKeyTokenMapper::invalidate (DELETE FROM oc_authtoken)
<- PublicKeyTokenProvider::invalidateToken
<- OC\User\Session::createSessionToken (TTransactional::atomic)
<- OCA\DAV\Connector\Sabre\Auth::validateUserPass -> Sabre ServiceUnavailable (503)
```

Analysis: `createSessionToken` wraps `invalidateToken` + `generateToken` in `atomic()`, which opens a deferred transaction. `invalidateToken` first SELECTs the token (`mapper->getToken`) and then DELETEs it. In WAL mode, upgrading a read snapshot to a write fails immediately with SQLITE_BUSY when another connection committed since the snapshot was taken; SQLite does not consult the busy handler in this case, so PDO's default 60 s busy timeout (and any dbdriveroptions timeout) cannot help. The error reached the client within about one second while a concurrent request committed a small UPDATE on an app table.

### Steps to reproduce

1. Nextcloud on SQLite, two clients.
2. Client A issues short writes in a loop (any app table).
3. Client B logs in repeatedly with Basic Auth (e.g. WebDAV MKCOL without a session cookie).
4. Occasionally B receives 503, nextcloud.log shows the stack above.

### Expected behavior

The login either waits or retries; a transient SQLite lock should not surface as a failed request. Suggestion: retry the whole `atomic()` block on Doctrine `RetryableException` (like other retry-on-lock spots), or avoid the read-before-write by moving `mapper->getToken` out of the write transaction so the first statement in the transaction is the write.

### Environment

- Nextcloud Server: 35.0.3 (also on 33.0.x)
- Database: SQLite (journal_mode WAL)
- PHP: 8.3
- Install method: CI test instance; the mechanism applies to any SQLite install

Analysis assisted by AI; verified against server source and logs.
