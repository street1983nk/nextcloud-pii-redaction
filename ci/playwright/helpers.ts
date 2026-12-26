// Shared pieces of the acceptance specs (UI-SPEC, "Prüfvertrag"): users and
// file ids of ci/seed.sh, login, the job API as a user, WebDAV, the background
// job round, the readiness rules before a picture and the picture itself.
//
// No fixed waits anywhere: web-first assertions, waitForResponse and
// expect.poll only. Answers forged with page.route carry values of the closed
// lists below only (T-01-16-03); the real path of every state is proven by
// ci/flow.sh and the check scripts of plan 17.
import { expect, request, test, type APIRequestContext, type Locator, type Page, type TestInfo } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const APP_PATH = '/index.php/apps/pii_redaction';
export const ADMIN_PATH = '/index.php/settings/admin/pii_redaction';
export const FILES_PATH = '/index.php/apps/files/files';
export const CANARY = 'PIIKANARIE7Q4XZ9';

/**
 * Upper bound for one awaited browser answer (waitForResponse). Every wait of
 * the suite has a deadline of its own, so a hanging step fails within
 * seconds under its own name instead of running into the test timeout
 * (run 43600377522: 17 clicks without a deadline ate 68 minutes).
 */
export const RESPONSE_TIMEOUT = 30_000;

/** The fixtures of ci/make_fixtures.py and the stems that must never leak. */
export const PDF = 'Bescheid 2026-114.pdf';
export const DOCX = 'Antrag.docx';
export const ODT = 'Vermerk.odt';
export const TXT = 'notes.txt';
export const FILE_STEMS = ['Bescheid 2026-114', 'Antrag', 'Vermerk'] as const;

// -- closed lists (php/lib/Model, UI-SPEC) -----------------------------------

// Mirrors of php/lib/Model/{Status,Stage,Reason}.php; the contract test
// backend/tests/test_playwright_contract.py compares them value by value.
export const STATUSES = [
	'queued',
	'analyzing',
	'review',
	'submitted',
	'approved',
	'applying',
	'verified',
	'published',
	'failed',
	'stale',
	'cancelled',
	'expired',
	'confirm',
] as const;
export const STAGES = [
	'waiting',
	'fetching',
	'checking',
	'converting',
	'rendering',
	'indexing',
	'reading_images',
	'done',
] as const;
export const REASONS = [
	'encrypted_pdf',
	'unsupported_format',
	'too_many_pages',
	'out_of_memory',
	'repeatedly_stuck',
	'leak_detected',
	'check_error',
	'original_changed',
	'original_deleted',
	'target_not_writable',
	'backend_state_lost',
	'download_blocked',
	'not_readable',
	'render_failed',
	'backend_unavailable',
	'e2e_encrypted',
	'encrypted_document',
	'wrong_type',
	'damaged',
	'too_large',
	'unsafe_content',
	'signature_declined',
	'render_timeout',
	'protection_missing',
	'protection_broken',
	'too_many_conversions',
	'index_failed',
	'storage_full',
] as const;
export type JobStatus = (typeof STATUSES)[number];
export type JobStage = (typeof STAGES)[number];
export type JobReason = (typeof REASONS)[number];

// The closed list of hint words (plan 03-16, D-03-01): HintType of
// backend/src/pii_redaction_backend/index/model.py, in its order. A forged
// hint carries one of these words only; the contract test compares the list
// with the backend enum value by value.
export const HINT_TYPES = [
	'offpage_text',
	'invisible_text',
	'transparent_text',
	'white_text',
	'covered_text',
	'tiny_text',
	'hidden_layer',
	'actualtext_differs',
	'annotation_text',
	'form_field',
	'attachment',
	'older_revision',
	'bookmarks',
	'document_properties',
	'xmp_metadata',
	'hidden_text',
	'unused_header_footer',
	'comments',
	'tracked_changes',
	'embedded_object',
	'alt_text',
	'field_code',
	'hidden_part',
	'image_text_ocr',
	'image_text_unread',
	'ocr_low_resolution',
] as const;
export type HintWord = (typeof HINT_TYPES)[number];

/** The denominator of a hint rectangle (RECT_SCALE of index/model.py and hintWords.ts). */
export const RECT_SCALE = 10000;

/**
 * One hint in the form of the status answer and the start state (type, page,
 * rect, count): kind and position only, never content (T-03-05).
 */
export type ForgedHint = { type: HintWord; page: number | null; rect: [number, number, number, number] | null; count: number };

// -- users --------------------------------------------------------------------

export type User = { name: string; password: string };

function env(name: string): string {
	const value = process.env[name];
	if (value === undefined || value === '') {
		throw new Error(`${name} is not set; the specs run after ci/seed.sh in CI only`);
	}
	return value;
}

export function user(name: string): User {
	return { name, password: name === 'admin' ? env('ADMIN_PASS') : env('CI_PASS') };
}

export const users = {
	admin: (): User => user('admin'),
	alice: (): User => user('alice'),
	bob: (): User => user('bob'),
	carol: (): User => user('carol'),
	dora: (): User => user('dora'),
};

/** The user of a project: alice, dora (high contrast), elke, fleur or greta. */
export function projectUser(testInfo: TestInfo): User {
	const name = testInfo.project.metadata?.user;
	if (typeof name !== 'string' || name === '') {
		throw new Error(`project ${testInfo.project.name} names no user`);
	}
	return user(name);
}

export function language(testInfo: TestInfo): 'en' | 'de' | 'fr' | 'de-du' {
	return testInfo.project.metadata?.language;
}

/** The catalogue of the installed app by the language ci/seed.sh gave the user. */
export const CATALOGUES = { de: 'de_DE', fr: 'fr', 'de-du': 'de' } as const;

/**
 * A sentence as the user of the project reads it: the English source for an
 * English user, otherwise its entry in the catalogue the server of this run
 * ships. No sentence is written down here a second time, and a missing or
 * untranslated entry fails instead of passing as English. The one definition
 * of the suite (L-02-18): every spec imports it from here.
 *
 * sameAsSource admits an entry that equals its source, for the few released
 * sentences that read the same in a language ("Page %s" in French, 03-TEXTS.md
 * Gruppe 1); the entry still has to be in the catalogue.
 */
export function translated(testInfo: TestInfo, source: string, options: { sameAsSource?: boolean } = {}): string {
	const lang = language(testInfo);
	if (lang === 'en') {
		return source;
	}
	const text = catalogue(lang).translations?.[source];
	if (typeof text !== 'string' || text === '' || (text === source && options.sameAsSource !== true)) {
		throw new Error(`the catalogue ${CATALOGUES[lang]} has no translation of: ${source}`);
	}
	return text;
}

type Catalogue = { translations?: Record<string, unknown>; pluralForm?: unknown };

/** The catalogue the server of this run ships for one language. */
function catalogue(lang: keyof typeof CATALOGUES): Catalogue {
	const root = process.env.NC_ROOT;
	if (root === undefined || root === '') {
		throw new Error('NC_ROOT is not set; the catalogues are read from the installed app');
	}
	return JSON.parse(readFileSync(`${root}/apps/pii_redaction/l10n/${CATALOGUES[lang]}.json`, 'utf8')) as Catalogue;
}

// The two plural rules of the shipped catalogues; any other rule fails
// instead of picking a form by guess.
const PLURAL_RULES: Record<string, (count: number) => number> = {
	'nplurals=2; plural=(n != 1);': (count) => (count !== 1 ? 1 : 0),
	'nplurals=2; plural=(n > 1);': (count) => (count > 1 ? 1 : 0),
};

/**
 * A sentence of n() as the user of the project reads it for one count: the
 * English source pair, or the form the catalogue holds under its key
 * _singular_::_plural_, with %n replaced by the count.
 */
export function translatedPlural(testInfo: TestInfo, singular: string, plural: string, count: number): string {
	const lang = language(testInfo);
	if (lang === 'en') {
		return (count === 1 ? singular : plural).replace('%n', String(count));
	}
	const shipped = catalogue(lang);
	const forms = shipped.translations?.[`_${singular}_::_${plural}_`];
	const rule = PLURAL_RULES[String(shipped.pluralForm)];
	if (!Array.isArray(forms) || forms.length !== 2 || forms.some((form) => typeof form !== 'string' || form === '') || rule === undefined) {
		throw new Error(`the catalogue ${CATALOGUES[lang]} has no plural of: ${singular}`);
	}
	return (forms[rule(count)] as string).replace('%n', String(count));
}

/** Checks that need no picture per project run once, in en-w1280-light. */
export function isFunctional(testInfo: TestInfo): boolean {
	return testInfo.project.metadata?.functional === true;
}

export function isEnglish(testInfo: TestInfo): boolean {
	return language(testInfo) === 'en';
}

/** Somebody else who shares a file with the project user. */
export function sharer(testInfo: TestInfo): User {
	return projectUser(testInfo).name === 'alice' ? users.dora() : users.alice();
}

/** A user without any access to a job of the project user. */
export function stranger(testInfo: TestInfo): User {
	return projectUser(testInfo).name === 'alice' ? users.bob() : users.alice();
}

/** The suffix of the copy by the language of the initiator (UI-SPEC area 4), NFC. */
export function copySuffix(testInfo: TestInfo): string {
	switch (language(testInfo)) {
		case 'de':
		case 'de-du':
			return '_geschwärzt'.normalize('NFC');
		case 'fr':
			return '_caviardé'.normalize('NFC');
		default:
			return '_redacted';
	}
}

// -- ci/out -------------------------------------------------------------------

const OUT = fileURLToPath(new URL('../out/', import.meta.url));

/** The file ids ci/seed.sh wrote to ci/out/fileids.env. */
export function fileIds(): Record<string, number> {
	const path = `${OUT}fileids.env`;
	if (!existsSync(path)) {
		throw new Error('ci/out/fileids.env is missing, run ci/seed.sh first');
	}
	const ids: Record<string, number> = {};
	for (const line of readFileSync(path, 'utf8').split('\n')) {
		const match = /^([A-Z_]+)=(\d+)\s*$/.exec(line);
		if (match !== null) {
			ids[match[1]] = Number(match[2]);
		}
	}
	return ids;
}

export function fileId(name: string): number {
	const id = fileIds()[name];
	if (id === undefined) {
		throw new Error(`${name} is not in ci/out/fileids.env`);
	}
	return id;
}

/** The bytes of one fixture of ci/make_fixtures.py. */
export function fixture(name: string): Uint8Array {
	return readFileSync(`${OUT}fixtures/${name}`);
}

/** One round of the background jobs (PublishJob is a QueuedJob, cron mode). */
export function cronRound(): void {
	try {
		execFileSync('php', ['-f', `${env('NC_ROOT')}/cron.php`], { stdio: 'ignore', timeout: 120_000 });
	} catch {
		// A round that ends with an error is retried by the next poll.
	}
}

/** occ as the CI runner (the group folder ACL step of the rights picture). */
export function occ(...args: string[]): void {
	execFileSync('php', [`${env('NC_ROOT')}/occ`, ...args], { stdio: 'ignore', timeout: 120_000 });
}

// -- HTTP as a user -------------------------------------------------------------

/**
 * A request context with basic auth and OCS-APIRequest: without a session
 * cookie Nextcloud skips the CSRF check of the app routes (ci/lib.sh).
 */
export async function api(who: User): Promise<APIRequestContext> {
	return request.newContext({
		baseURL: process.env.NC_URL ?? 'http://localhost:8080',
		httpCredentials: { username: who.name, password: who.password, send: 'always' },
		extraHTTPHeaders: { 'OCS-APIRequest': 'true', Accept: 'application/json' },
	});
}

export async function withApi<T>(who: User, run: (context: APIRequestContext) => Promise<T>): Promise<T> {
	const context = await api(who);
	try {
		return await run(context);
	} finally {
		await context.dispose();
	}
}

/**
 * One context per user for the WebDAV helpers, kept for the whole worker: the
 * session cookie of the first request spares the server a fresh login per
 * call. Each login writes on oc_authtoken (createSessionToken invalidates old
 * tokens) and collided on SQLite with the writes of the backend, which the
 * server answers with 503 (run 43681966899). Real clients keep their session
 * too. Only for remote.php: the app routes need the cookie-free context of
 * api(), see there.
 */
const davContexts = new Map<string, Promise<APIRequestContext>>();

function davApi(who: User): Promise<APIRequestContext> {
	let context = davContexts.get(who.name);
	if (context === undefined) {
		context = api(who);
		davContexts.set(who.name, context);
	}
	return context;
}

function davPath(who: User, path: string): string {
	const encoded = path
		.normalize('NFC')
		.split('/')
		.filter((part) => part !== '')
		.map((part) => encodeURIComponent(part))
		.join('/');
	return `/remote.php/dav/files/${encodeURIComponent(who.name)}/${encoded}`;
}

/**
 * The bytes as a Node Buffer: Playwright sends only a Buffer as raw body and
 * serialises every other Uint8Array (TextEncoder, new Uint8Array) as JSON.
 */
function rawBody(bytes: Uint8Array): Uint8Array {
	return Buffer.isBuffer(bytes) ? bytes : Buffer.from(bytes);
}

export async function davPut(who: User, path: string, bytes: Uint8Array): Promise<void> {
	const context = await davApi(who);
	const response = await context.put(davPath(who, path), { data: rawBody(bytes) as never });
	expect([201, 204]).toContain(response.status());
}

/** The bytes of one file as the user reads them over WebDAV. */
export async function davGet(who: User, path: string): Promise<Uint8Array> {
	const context = await davApi(who);
	const response = await context.get(davPath(who, path));
	expect(response.status()).toBe(200);
	return response.body();
}

const PNG_MAGIC = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];

// Page 1 of a PDF read from stdin, as PNG on stdout. Nextcloud has no PDF
// preview provider without Imagick and Ghostscript, so the CI instance renders
// the copy in the backend container instead (UI-SPEC, picture "Platzhalter-Kopie":
// fetch over WebDAV, render in the container).
const RENDER_FIRST_PAGE = [
	'import sys, pymupdf',
	'with pymupdf.open(stream=sys.stdin.buffer.read(), filetype="pdf") as d:',
	'    sys.stdout.buffer.write(d[0].get_pixmap(dpi=110).tobytes("png"))',
].join('\n');

/** Shows a PNG alone on the page, decoded and complete, for its picture. */
export async function showPng(page: Page, png: Uint8Array): Promise<void> {
	let binary = '';
	for (const byte of png) {
		binary += String.fromCharCode(byte);
	}
	await page.setContent(`<img id="pii-copy-page" alt="" src="data:image/png;base64,${btoa(binary)}">`);
	const image = page.locator('#pii-copy-page');
	await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.complete && element.naturalWidth > 0)).toBe(true);
}

/** Page 1 of a PDF as PNG, rendered in the backend container of the CI run. */
export function renderFirstPage(pdf: Uint8Array): Uint8Array {
	const png = execFileSync('docker', ['exec', '-i', env('EXAPP_CONTAINER'), '/app/.venv/bin/python', '-I', '-c', RENDER_FIRST_PAGE], {
		input: rawBody(pdf),
		stdio: ['pipe', 'pipe', 'ignore'],
		timeout: 120_000,
		maxBuffer: 64 * 1024 * 1024,
	}) as Uint8Array;
	expect(Array.from(png.subarray(0, PNG_MAGIC.length))).toEqual(PNG_MAGIC);
	return png;
}

export async function davDelete(who: User, path: string): Promise<void> {
	const context = await davApi(who);
	const response = await context.delete(davPath(who, path));
	expect([204, 404]).toContain(response.status());
}

/** A fresh, empty folder: removed first, so a repeated run starts clean. */
export async function davFreshFolder(who: User, path: string): Promise<void> {
	await davDelete(who, path);
	const parts = path.split('/').filter((part) => part !== '');
	const context = await davApi(who);
	for (let i = 1; i <= parts.length; i++) {
		const response = await context.fetch(davPath(who, parts.slice(0, i).join('/')), { method: 'MKCOL' });
		expect([201, 405]).toContain(response.status());
	}
}

const PROPFIND = '<?xml version="1.0"?><d:propfind xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns"><d:prop><oc:fileid/><d:getetag/></d:prop></d:propfind>';

/** File id and etag of one path, or null when the user cannot see it. */
export async function davStat(who: User, path: string): Promise<{ fileId: number; etag: string } | null> {
	const context = await davApi(who);
	const response = await context.fetch(davPath(who, path), { method: 'PROPFIND', headers: { Depth: '0' }, data: PROPFIND });
	if (response.status() !== 207) {
		return null;
	}
	const body = await response.text();
	const id = /<oc:fileid>(\d+)<\/oc:fileid>/.exec(body);
	const etag = /<d:getetag>([^<]*)<\/d:getetag>/.exec(body);
	return id === null ? null : { fileId: Number(id[1]), etag: etag?.[1] ?? '' };
}

/**
 * File id and etag of one file found in the listing of its folder, or null
 * when the folder or the file is missing. For "is it there yet?" only: the
 * PROPFIND goes to the folder, so a miss is a 404 on the folder path. A
 * PROPFIND on the missing file itself makes Nextcloud log a NotFound
 * exception with the file name, and ci/canary.sh counts the test file names
 * in every log (run 43615560742).
 */
export async function davFind(who: User, folder: string, name: string): Promise<{ fileId: number; etag: string } | null> {
	const context = await davApi(who);
	const response = await context.fetch(davPath(who, folder), { method: 'PROPFIND', headers: { Depth: '1' }, data: PROPFIND });
	if (response.status() !== 207) {
		return null;
	}
	const body = await response.text();
	const wanted = decodeURIComponent(davPath(who, `${folder}/${name}`));
	for (const match of body.matchAll(/<d:response>([\s\S]*?)<\/d:response>/g)) {
		const href = /<d:href>([^<]*)<\/d:href>/.exec(match[1]);
		if (href === null || decodeURIComponent(href[1]).replace(/\/$/, '') !== wanted) {
			continue;
		}
		const id = /<oc:fileid>(\d+)<\/oc:fileid>/.exec(match[1]);
		const etag = /<d:getetag>([^<]*)<\/d:getetag>/.exec(match[1]);
		return id === null ? null : { fileId: Number(id[1]), etag: etag?.[1] ?? '' };
	}
	return null;
}

/** The names in one folder, decoded, exactly as the server stores them. */
export async function davList(who: User, path: string): Promise<string[]> {
	const context = await davApi(who);
	const response = await context.fetch(davPath(who, path), { method: 'PROPFIND', headers: { Depth: '1' }, data: PROPFIND });
	expect(response.status()).toBe(207);
	const body = await response.text();
	const own = decodeURIComponent(davPath(who, path)).replace(/\/$/, '');
	const names: string[] = [];
	for (const match of body.matchAll(/<d:href>([^<]*)<\/d:href>/g)) {
		const href = decodeURIComponent(match[1]).replace(/\/$/, '');
		if (href !== own) {
			names.push(href.slice(href.lastIndexOf('/') + 1));
		}
	}
	return names;
}

/** Uploads one fixture into a folder and returns its file id. */
export async function upload(who: User, folder: string, name: string, bytes: Uint8Array = fixture(name)): Promise<number> {
	await davPut(who, `${folder}/${name}`, bytes);
	const stat = await davStat(who, `${folder}/${name}`);
	expect(stat).not.toBeNull();
	return (stat as { fileId: number }).fileId;
}

/** The working folder of one test in one project; the name stays out of every picture but the file list. */
export function workFolder(testInfo: TestInfo, slug: string): string {
	return `pw-${testInfo.project.name}/${slug}`;
}

// -- shares ---------------------------------------------------------------------

const SHARES = '/ocs/v2.php/apps/files_sharing/api/v1/shares';

export type Share = { id: number; token: string };

/** A user share (type 0) or a public link (type 3); download switch as share attribute. */
export async function share(owner: User, path: string, options: { with?: User; download: boolean }): Promise<Share> {
	return withApi(owner, async (context) => {
		const form: Record<string, string> = {
			path: `/${path}`,
			shareType: options.with === undefined ? '3' : '0',
			permissions: '1',
		};
		if (options.with !== undefined) {
			form.shareWith = options.with.name;
			form.attributes = JSON.stringify([{ scope: 'permissions', key: 'download', value: options.download }]);
		} else if (!options.download) {
			form.hideDownload = 'true';
		}
		const response = await context.post(`${SHARES}?format=json`, { form });
		expect(response.status()).toBe(200);
		const data = (await response.json()).ocs.data;
		return { id: Number(data.id), token: String(data.token ?? '') };
	});
}

export async function setShareDownload(owner: User, shareId: number, download: boolean): Promise<void> {
	await withApi(owner, async (context) => {
		const response = await context.put(`${SHARES}/${shareId}?format=json`, {
			form: { attributes: JSON.stringify([{ scope: 'permissions', key: 'download', value: download }]) },
		});
		expect(response.status()).toBe(200);
	});
}

export async function unshare(owner: User, shareId: number): Promise<void> {
	await withApi(owner, async (context) => {
		const response = await context.delete(`${SHARES}/${shareId}?format=json`);
		expect(response.status()).toBe(200);
	});
}

/** Adds a user to the admin group (the admin pictures in German and French). */
export async function ensureAdmin(who: User): Promise<void> {
	await withApi(users.admin(), async (context) => {
		const response = await context.post(`/ocs/v2.php/cloud/users/${encodeURIComponent(who.name)}/groups?format=json`, { form: { groupid: 'admin' } });
		expect(response.status()).toBe(200);
	});
}

// -- jobs -------------------------------------------------------------------------

export type JobAnswer = { code: number; jobId: number | null; ahead: number | null; reason: string | null };

export async function startJob(who: User, id: number): Promise<JobAnswer> {
	return withApi(who, async (context) => {
		const response = await context.post(`${APP_PATH}/api/v1/jobs`, { data: { fileId: id } });
		const body = await response.json().catch(() => ({}));
		return {
			code: response.status(),
			jobId: typeof body.jobId === 'number' ? body.jobId : null,
			ahead: typeof body.ahead === 'number' ? body.ahead : null,
			reason: typeof body.reason === 'string' ? body.reason : null,
		};
	});
}

export type JobView = { status: JobStatus; stage: string | null; reason: string | null; outputFileId: number | null; outputName: string | null } & Record<string, unknown>;

export async function jobStatus(who: User, jobId: number): Promise<{ code: number; body: JobView | null; cacheControl: string }> {
	return withApi(who, async (context) => {
		const response = await context.get(`${APP_PATH}/api/v1/jobs/${jobId}`);
		const body = response.status() === 200 ? ((await response.json()) as JobView) : null;
		return { code: response.status(), body, cacheControl: response.headers()['cache-control'] ?? '' };
	});
}

/**
 * Polls the status of a job until it reaches one of the targets. With
 * withCron, every poll runs one background job round first (publishing).
 */
export async function waitFor(who: User, jobId: number, targets: JobStatus[], withCron = false): Promise<JobView> {
	let last: JobView | null = null;
	await expect
		.poll(
			async () => {
				if (withCron) {
					cronRound();
				}
				const { code, body } = await jobStatus(who, jobId);
				expect(code).toBe(200);
				last = body;
				return body?.status ?? '';
			},
			{ timeout: 180_000, intervals: [1_000, 2_000] },
		)
		.toMatch(new RegExp(`^(${targets.join('|')})$`));
	return last as unknown as JobView;
}

/** A job of the user on the file, run until review. */
export async function jobInReview(who: User, id: number): Promise<number> {
	const answer = await startJob(who, id);
	expect([200, 201]).toContain(answer.code);
	expect(answer.jobId).not.toBeNull();
	await waitFor(who, answer.jobId as number, ['review']);
	return answer.jobId as number;
}

/** Placeholder copy requested over the API and published by the background job. */
export async function publish(who: User, jobId: number): Promise<JobView> {
	await withApi(who, async (context) => {
		const response = await context.post(`${APP_PATH}/review/${jobId}/placeholder`);
		expect(response.status()).toBe(202);
	});
	return waitFor(who, jobId, ['published'], true);
}

/**
 * A job in review that a test may show in any forged state: one per project
 * user and fixture, each in its own folder (the PDF in pw-base-<user>, any
 * other fixture in pw-base-<user>-<extension>, so the fresh folder of one
 * never deletes the base of another). Starting again on the same file and
 * etag returns the open job (200), so every test of the project shares it.
 */
export async function baseJob(who: User, testInfo: TestInfo, name: string = PDF): Promise<number> {
	const extension = name.slice(name.lastIndexOf('.') + 1).toLowerCase();
	const folder = name === PDF ? `pw-base-${who.name}` : `pw-base-${who.name}-${extension}`;
	// Asked over the folder listing: a probe of the missing file would leave
	// its name in nextcloud.log (see davFind).
	let stat = await davFind(who, folder, name);
	if (stat === null) {
		await davFreshFolder(who, folder);
		await upload(who, folder, name);
		stat = await davStat(who, `${folder}/${name}`);
	}
	expect(stat, `base file of ${testInfo.project.name}`).not.toBeNull();
	return jobInReview(who, (stat as { fileId: number }).fileId);
}

// -- forged answers (closed lists only) -----------------------------------------

function inList<T extends string>(list: readonly T[], value: string | null | undefined, what: string): void {
	if (value !== null && value !== undefined && !list.includes(value as T)) {
		throw new Error(`${what} ${value} is not in the closed list`);
	}
}

export type Forged = {
	status: JobStatus;
	stage?: JobStage | null;
	reason?: JobReason | null;
	ahead?: number | null;
	pagesDone?: number | null;
	pagesTotal?: number | null;
	backendReady?: boolean;
	// Hints of the ready state (L-02-18): plain booleans, so no closed list.
	macrosRemoved?: boolean;
	ownerProtectionDropped?: boolean;
	// Plan 03-16 (D-03-01): the hints of the ready state and their
	// acknowledgment; empty and false unless a state sets them.
	hints?: ForgedHint[];
	hintsAcknowledged?: boolean;
};

function wholeIn(value: unknown, min: number, max: number): boolean {
	return typeof value === 'number' && Number.isInteger(value) && value >= min && value <= max;
}

/**
 * Every forged hint is one the page shows: a word of HINT_TYPES, a page of at
 * least 1 or null, a rectangle of four whole numbers in 0..RECT_SCALE with
 * x0 <= x1 and y0 <= y1 on a page or null, a count of at least 1. parseHints
 * in hintWords.ts drops anything else without a word, so a forged hint
 * outside this form would leave a row out of the picture unnoticed.
 */
function checkHints(hints: unknown, status: unknown): void {
	if (hints === undefined) {
		return;
	}
	if (!Array.isArray(hints)) {
		throw new Error('forged hints are not a list');
	}
	if (hints.length > 0 && status !== 'review') {
		throw new Error(`hints in status ${String(status)}: the server sends them in review only`);
	}
	for (const hint of hints as ForgedHint[]) {
		inList(HINT_TYPES, hint.type, 'hint word');
		if (hint.type === undefined || hint.type === null) {
			throw new Error('a forged hint has no word');
		}
		if (!wholeIn(hint.count, 1, Number.MAX_SAFE_INTEGER)) {
			throw new Error(`hint ${hint.type} has the count ${String(hint.count)}`);
		}
		if (hint.page !== null && !wholeIn(hint.page, 1, Number.MAX_SAFE_INTEGER)) {
			throw new Error(`hint ${hint.type} has the page ${String(hint.page)}`);
		}
		if (hint.rect !== null) {
			const [x0, y0, x1, y1] = hint.rect;
			if (hint.page === null || hint.rect.length !== 4 || !hint.rect.every((value) => wholeIn(value, 0, RECT_SCALE)) || x0 > x1 || y0 > y1) {
				throw new Error(`hint ${hint.type} has a rectangle the page drops`);
			}
		}
	}
}

function checkForged(forged: Forged): void {
	inList(STATUSES, forged.status, 'status');
	inList(STAGES, forged.stage, 'stage');
	inList(REASONS, forged.reason, 'reason');
	checkHints(forged.hints, forged.status);
}

function decodeBase64Utf8(value: string): string {
	const binary = atob(value);
	return new TextDecoder().decode(Uint8Array.from(binary, (char) => char.charCodeAt(0)));
}

function encodeBase64Utf8(value: string): string {
	let binary = '';
	for (const byte of new TextEncoder().encode(value)) {
		binary += String.fromCharCode(byte);
	}
	return btoa(binary);
}

const INITIAL_STATE = /(id="initial-state-pii_redaction-review"[^>]*value=")([^"]*)(")/;

/** The start state of the review page as the server rendered it. */
export async function initialState(page: Page): Promise<Record<string, unknown>> {
	const value = await page.locator('#initial-state-pii_redaction-review').getAttribute('value');
	expect(value).not.toBeNull();
	return JSON.parse(decodeBase64Utf8(value as string));
}

/**
 * Shows a real job of the user in a forged state: the review page of the
 * server is fetched for real, only the fields of its start state are swapped
 * for values of the closed lists, and the status route answers the same, so
 * the polling of open states holds still. The real path of these states is
 * proven by ci/flow.sh and plan 17 (UI-SPEC, readiness rule 5).
 */
export async function forgeState(page: Page, jobId: number, forged: Forged): Promise<void> {
	checkForged(forged);
	const fields = {
		status: forged.status,
		stage: forged.stage ?? null,
		reason: forged.reason ?? null,
		ahead: forged.ahead ?? null,
		pagesDone: forged.pagesDone ?? null,
		pagesTotal: forged.pagesTotal ?? null,
		backendReady: forged.backendReady ?? true,
		macrosRemoved: forged.macrosRemoved ?? false,
		ownerProtectionDropped: forged.ownerProtectionDropped ?? false,
		hints: forged.hints ?? [],
		hintsAcknowledged: forged.hintsAcknowledged ?? false,
	};
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}(\\?.*)?$`), async (route) => {
		const response = await route.fetch();
		const html = await response.text();
		expect(html).toMatch(INITIAL_STATE);
		const body = html.replace(INITIAL_STATE, (_all, head: string, value: string, tail: string) => {
			const state = { ...JSON.parse(decodeBase64Utf8(value)), ...fields };
			if (forged.status !== 'review') {
				delete state.image;
			}
			return head + encodeBase64Utf8(JSON.stringify(state)) + tail;
		});
		await route.fulfill({ response, body });
	});
	await forgeStatus(page, jobId, fields);
}

/** The status route answers with fixed fields (or a fixed error code). */
export async function forgeStatus(page: Page, jobId: number, fields: Record<string, unknown> | number): Promise<void> {
	if (typeof fields !== 'number') {
		inList(STATUSES, fields.status as string, 'status');
		inList(STAGES, fields.stage as string | null, 'stage');
		inList(REASONS, fields.reason as string | null, 'reason');
		checkHints(fields.hints, fields.status);
	}
	await page.route(new RegExp(`/apps/pii_redaction/api/v1/jobs/${jobId}$`), async (route) => {
		if (typeof fields === 'number') {
			await route.fulfill({ status: fields, contentType: 'application/json', body: '{}', headers: { 'Cache-Control': 'private, no-store' } });
			return;
		}
		const response = await route.fetch();
		const real = response.ok() ? await response.json() : {};
		await route.fulfill({
			status: 200,
			contentType: 'application/json',
			headers: { 'Cache-Control': 'private, no-store' },
			body: JSON.stringify({ ...real, ...fields }),
		});
	});
}

// -- pages -------------------------------------------------------------------------

export function reviewPath(jobId: number): string {
	return `${APP_PATH}/review/${jobId}`;
}

export function folderPath(folder: string): string {
	return `${FILES_PATH}?dir=${encodeURIComponent(`/${folder}`)}`;
}

const LOGIN_URL = /\/login(\?|$)/;

/**
 * The heading of the error page the Nextcloud core renders when the login request itself
 * fails with 500, in the three languages of the projects. Seen in CI on SQLite: POST
 * /index.php/login answered 500 with "database is locked" in nextcloud.log (lock in
 * PublicKeyTokenMapper::invalidate, core, not this app; debug ci-erster-lauf-phase01.md,
 * run 44346938238).
 */
const CORE_ERROR_HEADING = /^\s*(Interner Serverfehler|Internal Server Error|Erreur interne du serveur)\s*$/;

async function sendLoginForm(page: Page, who: User): Promise<void> {
	await page.locator('#user').fill(who.name);
	await page.locator('#password').fill(who.password);
	await page.locator('form[name="login"] [type="submit"], button[type="submit"]').first().click();
}

/** After sending the form: true when the core error page shows, false once the login is left. */
async function coreErrorAfterLogin(page: Page): Promise<boolean> {
	const heading = page.getByRole('heading', { name: CORE_ERROR_HEADING });
	let shown = false;
	await expect(async () => {
		shown = (await heading.count()) > 0;
		expect(shown || !LOGIN_URL.test(page.url())).toBe(true);
	}).toPass();
	return shown;
}

/**
 * Fill the login form the page shows right now and wait until it is gone.
 *
 * Exactly one new attempt, and only when the core answers the login with its own error
 * page; a wrong password or any other reason fails as before. The attempt is written to
 * the report as an annotation of the test, so a flaky core stays visible.
 */
export async function submitLogin(page: Page, who: User): Promise<void> {
	await sendLoginForm(page, who);
	if (await coreErrorAfterLogin(page)) {
		const note = `the Nextcloud core answered the login of ${who.name} with its error page; one new attempt`;
		// Visible in the CI log in every case, and in the report when a test is running.
		console.log(`login-retry: ${note}`);
		test.info().annotations.push({ type: 'login-retry', description: note });
		await page.goto('/index.php/login');
		await sendLoginForm(page, who);
	}
	await expect(page).not.toHaveURL(LOGIN_URL);
}

/**
 * Takes the first run wizard out of the DOM, in this document and in every
 * one the page loads afterwards.
 *
 * The app firstrunwizard stays enabled, so the instance keeps matching a real
 * Nextcloud (owner rule for the acceptance pictures): only its modal is
 * removed. It opens over the page at the first login of a user, covers the
 * review page with an opaque mask and swallows every click behind it (seen on
 * 17.12.2026 on the jump buttons of the hints section).
 */
export async function hideFirstRunWizard(page: Page): Promise<void> {
	await page.addInitScript(() => {
		const drop = (): void => {
			for (const element of document.querySelectorAll('#firstrunwizard')) {
				element.remove();
			}
		};
		const start = (): void => {
			drop();
			new MutationObserver(drop).observe(document.body, { childList: true });
		};
		if (document.body === null) {
			document.addEventListener('DOMContentLoaded', start);
		} else {
			start();
		}
	});
}

export async function login(page: Page, who: User): Promise<void> {
	await hideFirstRunWizard(page);
	await page.goto('/index.php/login');
	await submitLogin(page, who);
}

/** The text colour a CSS variable resolves to inside an element. */
export async function resolvedColor(scope: Locator, variable: string): Promise<string> {
	return scope.evaluate((element, name) => {
		const probe = document.createElement('span');
		probe.style.color = `var(${name})`;
		element.appendChild(probe);
		const color = getComputedStyle(probe).color;
		probe.remove();
		return color;
	}, variable);
}

export async function color(element: Locator): Promise<string> {
	return element.evaluate((node) => getComputedStyle(node).color);
}

/* -- contrast measurement (WCAG 2.1) ------------------------------------------ */

/** A colour with channels 0 to 255 and alpha 0 to 1. */
export type Rgba = { r: number; g: number; b: number; a: number };

const HEX_COLOUR = /^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
const FUNCTION_COLOUR = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*(?:[,/]\s*([\d.]+%?)\s*)?\)$/i;

/**
 * A colour as getComputedStyle writes it (rgb(), rgba(), the space form with
 * a slash, transparent) or as hex. Anything else throws: a colour this cannot
 * read must fail the measurement, never pass as black or white.
 */
export function parseColor(text: string): Rgba {
	const value = text.trim();
	if (value.toLowerCase() === 'transparent') {
		return { r: 0, g: 0, b: 0, a: 0 };
	}
	const hex = HEX_COLOUR.exec(value);
	if (hex !== null) {
		const digits = hex[1].length === 3 ? [...hex[1]].map((digit) => digit + digit).join('') : hex[1];
		const channel = (at: number) => Number.parseInt(digits.slice(at, at + 2), 16);
		return { r: channel(0), g: channel(2), b: channel(4), a: digits.length === 8 ? channel(6) / 255 : 1 };
	}
	const fn = FUNCTION_COLOUR.exec(value);
	if (fn !== null) {
		const alpha = fn[4] === undefined ? 1 : fn[4].endsWith('%') ? Number.parseFloat(fn[4]) / 100 : Number.parseFloat(fn[4]);
		return { r: Number(fn[1]), g: Number(fn[2]), b: Number(fn[3]), a: alpha };
	}
	throw new Error(`colour not readable for the contrast measurement: ${text}`);
}

/** The colour that shows when top lies over an opaque bottom (source over). */
export function composite(top: Rgba, bottom: Rgba): Rgba {
	const mix = (upper: number, lower: number) => upper * top.a + lower * (1 - top.a);
	return { r: mix(top.r, bottom.r), g: mix(top.g, bottom.g), b: mix(top.b, bottom.b), a: 1 };
}

/** Relative luminance after WCAG 2.1 (definition "relative luminance", sRGB). */
function relativeLuminance(colour: Rgba): number {
	const linear = (channel: number) => {
		const c = channel / 255;
		return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
	};
	return 0.2126 * linear(colour.r) + 0.7152 * linear(colour.g) + 0.0722 * linear(colour.b);
}

/**
 * The contrast ratio after WCAG 2.1, (L1 + 0.05) / (L2 + 0.05) with the
 * lighter colour on top. A foreground with alpha is laid over the background
 * first; the background has to be opaque.
 */
export function contrastRatio(fg: string | Rgba, bg: string | Rgba): number {
	const background = typeof bg === 'string' ? parseColor(bg) : bg;
	if (background.a !== 1) {
		throw new Error('the background of a contrast measurement has to be opaque');
	}
	const foreground = composite(typeof fg === 'string' ? parseColor(fg) : fg, background);
	const [light, dark] = [relativeLuminance(foreground), relativeLuminance(background)].sort((x, y) => y - x);
	return (light + 0.05) / (dark + 0.05);
}

/**
 * The contrast of an element's text against what actually paints behind it:
 * the background colours from the element up to the first opaque layer. A
 * background image anywhere below the transparent part of the stack fails the
 * measurement, because the theme picture decides the contrast then; that is
 * exactly the bug this gate exists for (review page without a page ground).
 */
export async function textContrast(target: Locator): Promise<number> {
	const colours = await target.evaluate((node) => {
		const layers: Array<{ color: string; image: boolean }> = [];
		for (let element: Element | null = node; element !== null; element = element.parentElement) {
			const style = getComputedStyle(element);
			layers.push({ color: style.backgroundColor, image: style.backgroundImage !== 'none' });
		}
		return { fg: getComputedStyle(node).color, layers };
	});
	const translucent: Rgba[] = [];
	let ground: Rgba | null = null;
	for (const layer of colours.layers) {
		if (layer.image) {
			throw new Error('the text stands on a background image without an opaque ground');
		}
		const colour = parseColor(layer.color);
		if (colour.a === 1) {
			ground = colour;
			break;
		}
		if (colour.a > 0) {
			translucent.push(colour);
		}
	}
	if (ground === null) {
		throw new Error('no opaque ground behind the text');
	}
	let background = ground;
	for (const layer of translucent.reverse()) {
		background = composite(layer, background);
	}
	return contrastRatio(colours.fg, background);
}

/** Vertical gap between the bottom of one element and the top of another. */
export async function gap(upper: Locator, lower: Locator): Promise<number> {
	const a = await upper.boundingBox();
	const b = await lower.boundingBox();
	expect(a).not.toBeNull();
	expect(b).not.toBeNull();
	return (b as { y: number }).y - ((a as { y: number; height: number }).y + (a as { height: number }).height);
}

/** Spinners the contract allows in a picture; they are masked, never waited out. */
function spinners(page: Page): Locator {
	return page.locator('.loading-icon:visible, .icon-loading:visible, .icon-loading-small:visible');
}

/**
 * Readiness before every picture (UI-SPEC "Bereitschaft"): fonts loaded,
 * every image in #pii-review complete, decoded and not empty, no aria-busy
 * left in the review area. Spinners that belong to the state stay and are
 * masked by screenshot().
 */
export async function ready(page: Page): Promise<void> {
	await page.evaluate(async () => {
		await document.fonts.ready;
	});
	const images = page.locator('#pii-review img');
	for (let i = 0; i < (await images.count()); i++) {
		const image = images.nth(i);
		await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.complete && element.naturalWidth > 0)).toBe(true);
		await image.evaluate((element: HTMLImageElement) => element.decode());
	}
	await expect(page.locator('#pii-review [aria-busy="true"]')).toHaveCount(0);
}

/**
 * A neutral page image without any content (T-03-42): one flat light grey
 * area of the given size, drawn by the browser of the test, as PNG bytes.
 */
export async function neutralPng(page: Page, width: number, height: number): Promise<Uint8Array> {
	const encoded = await page.evaluate(
		([w, h]) => {
			const canvas = document.createElement('canvas');
			canvas.width = w;
			canvas.height = h;
			const context = canvas.getContext('2d');
			if (context === null) {
				throw new Error('no 2d context for the neutral page image');
			}
			context.fillStyle = '#eeeeee';
			context.fillRect(0, 0, w, h);
			return canvas.toDataURL('image/png').split(',')[1];
		},
		[width, height] as const,
	);
	const bytes = Uint8Array.from(atob(encoded), (char) => char.charCodeAt(0));
	expect(Array.from(bytes.subarray(0, PNG_MAGIC.length))).toEqual(PNG_MAGIC);
	return bytes;
}

/** Answers one page image of a job with fixed PNG bytes, private and no-store like the server. */
export async function forgePageImage(page: Page, jobId: number, pageNumber: number, png: Uint8Array): Promise<void> {
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}/page/${pageNumber}(\\?.*)?$`), (route) =>
		route.fulfill({
			status: 200,
			contentType: 'image/png',
			headers: { 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff' },
			body: rawBody(png) as never,
		}),
	);
}

/** How far the review area scrolls past its own height (0 when all of it shows). */
async function reviewOverflow(page: Page): Promise<number> {
	return page.evaluate(() => {
		const area = document.getElementById('pii-review');
		return area === null ? 0 : area.scrollHeight - area.clientHeight;
	});
}

/**
 * One picture per project, surface and state:
 * screenshots/<project>__<surface>__<state>.png.
 *
 * From Nextcloud 33 on, #content is fixed to the window and the review page
 * scrolls inside #pii-review, so a full page picture holds the first screen
 * only (owner lesson: section picture with a fitted viewport, never full
 * page alone). The viewport grows by what the review area scrolls, until all
 * of it shows, and returns to its size after the picture. Every element in
 * inPicture must then lie inside the picture, or the test fails by name.
 */
export async function screenshot(page: Page, surface: string, state: string, testInfo: TestInfo, inPicture: Locator[] = []): Promise<void> {
	await ready(page);
	const viewport = page.viewportSize();
	const extra = await reviewOverflow(page);
	if (viewport !== null && extra > 0) {
		await page.setViewportSize({ width: viewport.width, height: viewport.height + extra });
		await expect.poll(() => reviewOverflow(page), { message: 'the review area fits the grown viewport' }).toBeLessThanOrEqual(0);
	}
	try {
		const height = page.viewportSize()?.height ?? 0;
		for (const target of inPicture) {
			await expect(target).toBeVisible();
			const box = await target.boundingBox();
			expect(box, 'element of the picture has a box').not.toBeNull();
			const shown = box as { y: number; height: number };
			expect(shown.y, 'top edge of the element inside the picture').toBeGreaterThanOrEqual(0);
			expect(shown.y + shown.height, 'bottom edge of the element inside the picture').toBeLessThanOrEqual(height);
		}
		await page.screenshot({
			path: `screenshots/${testInfo.project.name}__${surface}__${state}.png`,
			fullPage: true,
			animations: 'disabled',
			caret: 'hide',
			mask: [spinners(page)],
		});
	} finally {
		if (viewport !== null && extra > 0) {
			await page.setViewportSize(viewport);
		}
	}
}

// -- toasts -----------------------------------------------------------------------

// @nextcloud/dialogs 8 (bundled by the app) renders a toast as a Vue
// component: role "alert" for errors (assertive), role "status" otherwise,
// CSS module classes _toast_<type>_<hash> and a close button (NcButton). The
// live regions of its container carry aria-live but no role, so they never
// match. There is no toastify any more.
const TOASTS = ':is([role="alert"], [role="status"])[class*="_toast_"]';

export type ToastKind = 'success' | 'info' | 'warning' | 'error';

function toasts(page: Page): Locator {
	return page.locator(TOASTS);
}

/** The newest toast once it is fully shown. */
export async function toast(page: Page): Promise<Locator> {
	const shown = toasts(page).last();
	await expect(shown).toBeVisible();
	await expect.poll(() => shown.evaluate((element) => getComputedStyle(element).opacity)).toBe('1');
	return shown;
}

/** Type of a toast: the role the library sets and its type class. */
export async function expectToastKind(shown: Locator, kind: ToastKind): Promise<void> {
	await expect(shown).toHaveAttribute('role', kind === 'error' ? 'alert' : 'status');
	await expect(shown).toHaveClass(new RegExp(`(^|\\s)_toast_${kind}_`));
}

/** The close button of a toast; the message itself holds no button. */
export function toastClose(shown: Locator): Locator {
	return shown.getByRole('button');
}

/**
 * Closes every toast, so none reaches into the next picture. Bounded: one
 * round per toast open at the start plus one for a success toast that leaves
 * by itself (10 s) between count and click; every step has its own deadline.
 * The close button must lie inside the viewport: a toast the user cannot
 * reach fails here by name instead of a click that retries until the test
 * timeout.
 */
export async function closeToast(page: Page): Promise<void> {
	const all = toasts(page);
	for (let round = (await all.count()) + 1; round > 0; round--) {
		const left = await all.count();
		if (left === 0) {
			break;
		}
		const close = toastClose(all.first());
		try {
			await expect(close, 'close button of the toast inside the viewport').toBeInViewport({ timeout: 5_000 });
			await close.click({ timeout: 5_000 });
		} catch (error) {
			// Only a toast that has left meanwhile excuses the failure.
			if ((await all.count()) < left) {
				continue;
			}
			throw error;
		}
		await expect(all).toHaveCount(left - 1);
	}
	await expect(all, 'all toasts closed').toHaveCount(0);
}

// -- the Files app -------------------------------------------------------------------

export function row(page: Page, name: string): Locator {
	return page.locator(`[data-cy-files-list-row-name="${name}"]`);
}

/**
 * The toggle of the action menu of one row. Inline actions ("Restore" in the
 * trash bin, "Shared by ..." on a received share) stand in front of it in the
 * same cell, so the first button is not the menu. NcActions marks its trigger
 * with the class action-item__menutoggle.
 */
export function rowMenuToggle(entry: Locator): Locator {
	return entry.locator('[data-cy-files-list-row-actions] .action-item__menutoggle');
}

/** Action menus shown right now; a closing menu stays visible for a moment. */
function openMenus(page: Page): Locator {
	return page.locator('[role="menu"]:visible');
}

/**
 * Opens the action menu of one row (UI-SPEC: data-cy-files-list-row-actions).
 * The menu of an earlier row must be gone first, otherwise its entries count
 * twice (run 43600377522: strict mode, two visible entries after Escape).
 */
export async function openRowMenu(page: Page, name: string): Promise<void> {
	const entry = row(page, name);
	await expect(entry).toBeVisible();
	await expect(openMenus(page), 'no other action menu open').toHaveCount(0);
	await rowMenuToggle(entry).click();
	await expect(openMenus(page), 'exactly one action menu open').toHaveCount(1);
}

/** Closes the open action menu and waits until it has left the page. */
export async function closeRowMenu(page: Page): Promise<void> {
	await page.keyboard.press('Escape');
	await expect(openMenus(page), 'action menu closed').toHaveCount(0);
}

/**
 * The action in the menu that is open now. A closed menu of an earlier row
 * stays in the DOM (hidden), so only the visible entry counts.
 */
export function startAction(page: Page): Locator {
	return page.locator('[data-cy-files-list-row-action="pii_redaction-start"]').filter({ visible: true });
}

/** The action label in the three languages (UI-SPEC area 1). */
export const ACTION_NAME = /^(Redact \/ pseudonymize|Schwärzen \/ Pseudonymisieren|Caviarder \/ pseudonymiser)$/;
