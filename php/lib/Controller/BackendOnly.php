<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Controller;

use OCA\PiiRedaction\AppInfo\Application;
use OCP\AppFramework\Http;
use OCP\AppFramework\Http\DataResponse;

/**
 * The one check behind every route of the container: did the backend of this
 * app sign this very request?
 *
 * ExAppRequired does not answer that. It asks the session whether some ExApp
 * was authenticated, and AppAPI leaves that mark in place when a later
 * request of the same session brings a wrong secret
 * (AppAPIService::validateExAppRequestToNC). The EX-APP-ID header is what the
 * caller wrote, not what AppAPI confirmed. So another ExApp could sign in as
 * itself, keep its session and then call under the id of the backend.
 *
 * Without a cookie there is no earlier session: the mark ExAppRequired saw was
 * set while this request was read, and AppAPI sets it only after it compared
 * the secret with the one of the app in EX-APP-ID. Then, and only then, the
 * header is proof. AppAPI offers no public call to check the secret itself.
 * The backend keeps no cookies (new_client in nc.py), so any cookie means the
 * request is not one of ours, or something on the way added to it: refused.
 *
 * The header is what the client sent; the two cookies are what the server
 * itself would open a session with. They are asked for as well, in case the
 * header gets lost between the web server and PHP and the cookies do not.
 *
 * For controllers with a $logger; tests/test_php_gates.py (rule 1) holds every
 * ExAppRequired route to this check.
 */
trait BackendOnly {
	/** The key of the session data (CryptoWrapper::COOKIE_NAME of the server, no public constant). */
	private const SESSION_KEY_COOKIE = 'oc_sessionPassphrase';

	/** Null for the backend of this app, else the answer to return at once. */
	private function rejectForeignCaller(): ?DataResponse {
		$callerAppId = $this->request->getHeader('EX-APP-ID');
		$withCookie = $this->request->getHeader('Cookie') !== ''
			|| $this->request->getCookie(self::SESSION_KEY_COOKIE) !== null
			|| $this->request->getCookie((string)session_name()) !== null;
		if ($callerAppId === Application::BACKEND_APP_ID && !$withCookie) {
			return null;
		}

		$this->logger->warning('PII Redaction: backend route refused', [
			'app' => $callerAppId,
			'reason' => $withCookie ? 'cookie' : 'app',
		]);

		return new DataResponse(
			['error' => 'This route is reserved for the PII Redaction backend.'],
			Http::STATUS_FORBIDDEN,
		);
	}
}
