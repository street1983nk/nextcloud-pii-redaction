// Surface 2 of the UI-SPEC: the review page /apps/pii_redaction/review/{jobId}
// in every state of its state table, plus the first page of the placeholder
// copy, fetched over WebDAV and rendered in the backend container (surface 4).
//
// Real runs for ready (PDF, DOCX, ODT), copy being created and created, file
// changed, file deleted, download blocked afterwards, a refusal of the
// pre-check with its reason, the signature notice with both buttons (plan
// 02-23, files of ci/make_corpus.py --e2e) and every "not
// available" (stranger, group folder ACL, share taken back). The queue, run,
// failure, expired and polling states are forged on a real job with values of
// the closed lists only (helpers.forgeState); their real path is ci/flow.sh
// and plan 17. The forged states run on the PDF base job, except
// render_timeout, which only arises in the soffice step and runs on the DOCX
// (FAILURE_FILES, owner 29.11.2026).
//
// Plan 02-39 (L-02-18): the other eight refusals of the pre-check, the
// protection_broken failure and the two hints of the ready state (macros
// removed, owner protection dropped) are forged on the same base job. Their
// real path: ci/refusals.sh (encrypted_pdf, encrypted_document,
// too_many_pages, e2e), the container corpus 47 of 47 for the verdicts of the
// pre-check, plans 02-29 to 02-32 for the new words and flags. Each of them
// asserts its title and remedy against the shipped catalogue (REFUSAL_TEXTS,
// translated()), so a missing case shows as a red run, never as a picture of
// the fallback card.
//
// Mandatory assertions: no file name in DOM, title and start state for "not
// available" and "deleted"; no-store on image and status, nosniff on the
// image; focus in #pii-review-state after "Create placeholder copy"; the
// canary PIIKANARIE7Q4XZ9 nowhere in the DOM; card text in
// var(--color-main-text); 16 px from status card to the next block; no
// horizontal scrolling at 320 px.
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
	CANARY,
	DOCX,
	FILE_STEMS,
	ODT,
	PDF,
	RESPONSE_TIMEOUT,
	baseJob,
	color,
	contrastRatio,
	davDelete,
	davFreshFolder,
	davGet,
	davPut,
	fileId,
	fixture,
	forgeState,
	forgeStatus,
	gap,
	initialState,
	isEnglish,
	isFunctional,
	jobInReview,
	jobStatus,
	language,
	login,
	occ,
	projectUser,
	renderFirstPage,
	resolvedColor,
	reviewPath,
	screenshot,
	setShareDownload,
	share,
	showPng,
	sharer,
	startJob,
	textContrast,
	translated,
	unshare,
	upload,
	users,
	waitFor,
	workFolder,
	type Forged,
	type User,
} from './helpers';

const NEUTRAL_HEADING = /^(Review|Prüfung|Vérification)$/;
const STATE = '#pii-review-state';
const BACKEND_NOT_READY = /^(PII Redaction is not ready|PII Redaction ist gerade nicht bereit|PII Redaction n'est pas prêt)$/;

async function openReview(page: Page, jobId: number): Promise<number> {
	const response = await page.goto(reviewPath(jobId));
	await expect(page.locator('#pii-review h2')).toBeVisible();
	await expectReadableFrame(page);
	return response?.status() ?? 0;
}

/**
 * Heading, meta line and page counter reach 4.5:1 against what actually
 * paints behind them. textContrast refuses a theme picture below the text,
 * so a review page without its own page ground fails here in every state.
 */
async function expectReadableFrame(page: Page): Promise<void> {
	expect(await textContrast(page.locator('#pii-review h2'))).toBeGreaterThanOrEqual(4.5);
	for (const muted of ['.pii-review__meta', '.pii-review__counter', '.pii-review__caption']) {
		const lines = page.locator(`#pii-review ${muted}:visible`);
		const count = await lines.count();
		for (let i = 0; i < count; i++) {
			expect(await textContrast(lines.nth(i))).toBeGreaterThanOrEqual(4.5);
		}
	}
}

/** The canary of the fixtures is never on the page: only the image shows content. */
async function expectNoCanary(page: Page): Promise<void> {
	expect(await page.content()).not.toContain(CANARY);
}

/** No file name in the DOM, the document title or the start state. */
async function expectNoFileName(page: Page): Promise<void> {
	const content = await page.content();
	const title = await page.evaluate(() => document.title);
	const state = JSON.stringify(await initialState(page));
	for (const stem of FILE_STEMS) {
		expect(content).not.toContain(stem);
		expect(title).not.toContain(stem);
		expect(state).not.toContain(stem);
	}
	expect(await initialState(page)).not.toHaveProperty('fileName');
	await expect(page.locator('#pii-review h2')).toHaveText(NEUTRAL_HEADING);
}

/** Text in the cards keeps the main text colour, never the muted grey. */
async function expectCardText(page: Page): Promise<void> {
	const root = page.locator('#pii-review');
	const main = await resolvedColor(root, '--color-main-text');
	const muted = await resolvedColor(root, '--color-text-maxcontrast');
	const texts = page.locator('#pii-review .pii-note__title:visible, #pii-review .pii-note__text:visible');
	const count = await texts.count();
	expect(count).toBeGreaterThan(0);
	for (let i = 0; i < count; i++) {
		expect(await textContrast(texts.nth(i))).toBeGreaterThanOrEqual(4.5);
		expect(await color(texts.nth(i))).toBe(main);
		if (main !== muted) {
			expect(await color(texts.nth(i))).not.toBe(muted);
		}
	}
}

// -- forged states (closed lists) ---------------------------------------------

type ForgedShot = { state: string; forged: Forged; file?: string; check?: (page: Page, testInfo: TestInfo) => Promise<void> };

// One picture per reason of the UI-SPEC table; check_error stands for
// "any other reason" (it has no sentence of its own).
const FAILURE_REASONS = [
	'render_failed',
	'out_of_memory',
	'repeatedly_stuck',
	'backend_state_lost',
	'target_not_writable',
	'check_error',
	'render_timeout',
	// L-02-09: a failure, not a refusal, but with a card of its own, so its
	// sentences stand in REFUSAL_TEXTS too.
	'protection_broken',
] as const;

// The refusals of the pre-check that are forged (L-02-18). wrong_type is not
// here: it stays the real run further down (plan 02-23).
const REFUSAL_REASONS = [
	'encrypted_pdf',
	'encrypted_document',
	'damaged',
	'too_large',
	'too_many_pages',
	'unsafe_content',
	'unsupported_format',
	'protection_missing',
] as const;

// Title and remedy of each card as released in 02-TEXTS.md. The English source
// is the key of the catalogue, so translated() finds the sentence the user of
// the project reads; the eight refusals plus protection_broken, no more and no
// fewer (test_playwright_contract.py).
const REFUSAL_TEXTS: Record<string, [string, string]> = {
	encrypted_pdf: ['The PDF is password-protected', 'Remove the password and analyse the file again.'],
	encrypted_document: ['The document is password-protected', 'Save it without a password and analyse the file again.'],
	damaged: ['The file is damaged', 'Open it in the original program, save it again and analyse that.'],
	too_large: ['The file is too large to analyse', 'It exceeds a safety limit. Split it into smaller files or reduce the images.'],
	too_many_pages: ['The document has more than 300 pages', 'Split it into parts of at most 300 pages and analyse each part.'],
	unsafe_content: ['The file contains unsafe parts', 'It was not analysed, for protection. Save it as PDF in the original program and analyse that.'],
	unsupported_format: ['Format not supported', 'Only PDF, DOCX and ODT can be analysed.'],
	protection_missing: [
		'Word and ODT files cannot be analysed on this server',
		'A protection for the conversion is missing. Save the document as PDF and analyse that file, or tell your administrators.',
	],
	protection_broken: [
		'The analysis is not possible right now',
		'A protection for the analysis could not be started. Tell your administrators and analyse the file again afterwards.',
	],
};

/**
 * The card of a reason shows its own title and remedy, not the fallback card
 * ("The analysis failed"), which a missing case in failure() or a missing
 * catalogue key would put there; then the colour checks of every card.
 */
function expectRefusalText(reason: string): (page: Page, testInfo: TestInfo) => Promise<void> {
	const pair = REFUSAL_TEXTS[reason];
	if (pair === undefined) {
		throw new Error(`REFUSAL_TEXTS has no sentences for ${reason}`);
	}
	const [title, remedy] = pair;
	return async (page, testInfo) => {
		await expect(page.locator(`${STATE} .pii-note__title`)).toHaveText(translated(testInfo, title));
		await expect(page.locator(`${STATE} .pii-note__text`).first()).toHaveText(translated(testInfo, remedy));
		await expectCardText(page);
	};
}

// The two hints of the ready state (php/src/ReviewPlaceholder.vue): each is one
// info card with one sentence and no title.
const MACROS_NOTE = 'Macros were removed for the analysis. The original stays unchanged.';
const OWNER_PROTECTION_NOTE =
	'The copy does not carry the print, copy and change restrictions of the original. Set them again in the copy before handing it out. The original stays unchanged.';

/**
 * Exactly one card with the sentence of the hint, and the other hint absent:
 * a swapped condition in the Vue would show the wrong card or both.
 */
function expectOneHint(shown: string, absent: string): (page: Page, testInfo: TestInfo) => Promise<void> {
	return async (page, testInfo) => {
		const sentence = translated(testInfo, shown);
		const note = page.locator('#pii-review .pii-note__text', { hasText: sentence });
		await expect(note).toHaveCount(1);
		await expect(note).toBeVisible();
		await expect(note).toHaveText(sentence);
		await expect(page.locator('#pii-review .pii-note__text', { hasText: translated(testInfo, absent) })).toHaveCount(0);
	};
}

// render_timeout only arises in the soffice step (DOCX/ODT), and its card asks
// for a PDF, so its state runs on the DOCX fixture (owner 29.11.2026); every
// other reason stays on the PDF base job.
const FAILURE_FILES: Partial<Record<(typeof FAILURE_REASONS)[number], string>> = { render_timeout: DOCX };

const FORGED: ForgedShot[] = [
	{ state: 'warteschlange-als-naechstes', forged: { status: 'queued', stage: 'waiting', ahead: 0 } },
	{ state: 'warteschlange-n-davor', forged: { status: 'queued', stage: 'waiting', ahead: 3 } },
	{
		state: 'warteschlange-backend-nicht-bereit',
		forged: { status: 'queued', stage: 'waiting', ahead: 0, backendReady: false },
		check: async (page) => {
			// 16 px from the status area to the next block (UI-SPEC, spacing md).
			const next = page.locator(`${STATE} + *`);
			await expect(next).toBeVisible();
			expect(Math.abs((await gap(page.locator(STATE), next)) - 16)).toBeLessThanOrEqual(1);
		},
	},
	{ state: 'lauf-waiting', forged: { status: 'analyzing', stage: 'waiting' } },
	{ state: 'lauf-fetching', forged: { status: 'analyzing', stage: 'fetching' } },
	{ state: 'lauf-converting', forged: { status: 'analyzing', stage: 'converting' } },
	{
		state: 'lauf-rendering',
		forged: { status: 'analyzing', stage: 'rendering', pagesDone: 1, pagesTotal: 2 },
		check: async (page) => {
			await expect(page.locator('#pii-review [role="progressbar"], #pii-review progress').first()).toBeVisible();
		},
	},
	...FAILURE_REASONS.map((reason) => ({
		state: `fehlgeschlagen-${reason}`,
		forged: { status: 'failed', reason } as Forged,
		file: FAILURE_FILES[reason],
		check: reason in REFUSAL_TEXTS ? expectRefusalText(reason) : expectCardText,
	})),
	...REFUSAL_REASONS.map((reason) => ({
		state: `abgelehnt-${reason}`,
		forged: { status: 'failed', reason } as Forged,
		check: expectRefusalText(reason),
	})),
	{ state: 'abgelaufen', forged: { status: 'expired', reason: null }, check: expectCardText },
	{
		state: 'bereit-backend-nicht-bereit',
		forged: { status: 'review', backendReady: false },
		check: async (page) => {
			await expect(page.getByText(BACKEND_NOT_READY)).toBeVisible();
			await expect(page.locator('#pii-placeholder')).toBeDisabled();
			await expect(page.locator('#pii-review img')).toHaveCount(0);
		},
	},
	{
		state: 'bereit-makros-entfernt',
		forged: { status: 'review', macrosRemoved: true },
		check: expectOneHint(MACROS_NOTE, OWNER_PROTECTION_NOTE),
	},
	{
		state: 'bereit-besitzerschutz-entfaellt',
		forged: { status: 'review', ownerProtectionDropped: true },
		check: expectOneHint(OWNER_PROTECTION_NOTE, MACROS_NOTE),
	},
];

test('Prüfseite: Warteschlange, Lauf, Fehlgründe, Ablehnungen, Hinweise und Abgelaufen (geschlossene Liste)', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const jobs = new Map<string, number>([[PDF, await baseJob(who, testInfo)]]);
	await login(page, who);

	for (const shot of FORGED) {
		const file = shot.file ?? PDF;
		if (!jobs.has(file)) {
			jobs.set(file, await baseJob(who, testInfo, file));
		}
		const jobId = jobs.get(file) as number;
		await page.unrouteAll({ behavior: 'wait' });
		await forgeState(page, jobId, shot.forged);
		expect(await openReview(page, jobId)).toBe(200);
		if (shot.forged.status === 'review') {
			// UI-SPEC Fläche 2, Aufbau: in "ready" the status area holds neither
			// a line nor a card; the backend warning (5) and the placeholder
			// card (6) follow it.
			await expect(page.locator(STATE)).toBeEmpty();
		} else {
			await expect(page.locator(STATE)).not.toBeEmpty();
		}
		await shot.check?.(page, testInfo);
		if (shot.file !== undefined) {
			// The heading names the file: proves the state runs on that job.
			await expect(page.locator('#pii-review h2')).toHaveText(shot.file);
		}
		if (shot.state === 'fehlgeschlagen-render_timeout' && language(testInfo) === 'fr') {
			// The deployed catalogue keeps U+2011 in Enregistrez‑le and téléversez‑le.
			// The card has a text paragraph and a link paragraph with the same class,
			// so the locator keeps the one with "PDF" and counts it first.
			const note = page.locator('#pii-review .pii-note__text').filter({ visible: true }).filter({ hasText: 'PDF' });
			await expect(note).toHaveCount(1);
			await expect(note).toContainText('Enregistrez‑le');
			await expect(note).toContainText('téléversez‑le');
			await expect(note).not.toContainText('z-le');
		}
		await expectNoCanary(page);
		await screenshot(page, 'pruefseite', shot.state, testInfo);
	}
});

test('Prüfseite: Stand nicht aktualisiert (503) und Sitzung abgelaufen (401)', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	await forgeState(page, jobId, { status: 'queued', stage: 'waiting', ahead: 0 });
	await forgeStatus(page, jobId, 503);
	await openReview(page, jobId);
	await expect(page.getByText(/Status not updated|Stand nicht aktualisiert|État non mis à jour/)).toBeVisible();
	await screenshot(page, 'pruefseite', 'stand-nicht-aktualisiert', testInfo);

	await page.unrouteAll({ behavior: 'wait' });
	await forgeState(page, jobId, { status: 'queued', stage: 'waiting', ahead: 0 });
	await forgeStatus(page, jobId, 401);
	await openReview(page, jobId);
	await expect(page.getByText(/session has expired|Sitzung ist abgelaufen|session a expiré/)).toBeVisible();
	await expect(page.getByRole('button', { name: /Reload page|Seite neu laden|Recharger la page/ })).toBeVisible();
	await screenshot(page, 'pruefseite', 'sitzung-abgelaufen', testInfo);
});

// -- real runs ---------------------------------------------------------------------

test('Prüfseite bereit mit Seite 1 für PDF, DOCX und ODT', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'ready');
	await davFreshFolder(who, folder);
	const jobs: Array<[string, number]> = [['pdf', await baseJob(who, testInfo)]];
	for (const [kind, name] of [['docx', DOCX], ['odt', ODT]] as const) {
		jobs.push([kind, await jobInReview(who, await upload(who, folder, name))]);
	}
	await login(page, who);

	for (const [kind, jobId] of jobs) {
		expect(await openReview(page, jobId)).toBe(200);
		const image = page.locator('#pii-review img');
		await expect(image).toBeVisible();
		const alt = (await image.getAttribute('alt')) ?? '';
		for (const stem of FILE_STEMS) {
			expect(alt).not.toContain(stem);
		}
		await expect(page.locator('#pii-placeholder')).toBeEnabled();
		await expectNoCanary(page);
		await expectCardText(page);
		await screenshot(page, 'pruefseite', `bereit-${kind}`, testInfo);
	}

	if (isFunctional(testInfo)) {
		const jobId = jobs[0][1];
		// Status and image: private, no-store; the image also nosniff.
		const status = await jobStatus(who, jobId);
		expect(status.cacheControl).toContain('no-store');
		const picture = await page.request.get(`${reviewPath(jobId)}/page/1`);
		expect(picture.status()).toBe(200);
		expect(picture.headers()['cache-control'] ?? '').toContain('no-store');
		expect(picture.headers()['x-content-type-options']).toBe('nosniff');
		expect(picture.headers()['content-type']).toContain('image/png');

		// 320 px (400 % zoom): no horizontal scrolling besides the image.
		await openReview(page, jobId);
		await page.setViewportSize({ width: 320, height: 900 });
		await expect(page.locator('#pii-review img')).toBeVisible();
		const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
		expect(overflow).toBeLessThanOrEqual(0);
	}
});

test('Prüfseite: Seite 1 nicht abrufbar (Bild 502)', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}/page/1(\\?.*)?$`), (route) => route.fulfill({ status: 502, body: '' }));

	// Not openReview: the figure with its caption is on the page until the
	// image answers 502, then the card replaces it. Measuring the frame before
	// that swap counts a caption that is gone at the next read (run
	// 44322550281, en-w1280-dark), so the frame is measured in the final state.
	await page.goto(reviewPath(jobId));
	await expect(page.locator('#pii-review h2')).toBeVisible();
	await expect(page.getByRole('button', { name: /Load again|Erneut laden|Recharger$/ })).toBeVisible();
	await expect(page.locator('#pii-review img')).toHaveCount(0);
	await expectReadableFrame(page);
	await expectCardText(page);
	await screenshot(page, 'pruefseite', 'seite-nicht-abrufbar', testInfo);
});

test('Prüfseite: Kopie wird angelegt, Kopie angelegt, erste Seite der Kopie', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'copy');
	await davFreshFolder(who, folder);
	const jobId = await jobInReview(who, await upload(who, folder, PDF));
	await login(page, who);
	await openReview(page, jobId);

	await page.locator('#pii-placeholder').click();
	// Focus moves to the new status line (UI-SPEC, Fokuspunkte).
	await expect(page.locator(STATE)).toBeFocused();
	await expect(page.locator(`${STATE} .pii-review__line`)).toBeVisible();
	await expect(page.locator('#pii-placeholder')).toHaveCount(0);
	await screenshot(page, 'pruefseite', 'kopie-wird-angelegt', testInfo);

	const done = await waitFor(who, jobId, ['published'], true);
	await expect(page.locator(`${STATE} .pii-note__title`)).toBeVisible({ timeout: 30_000 });
	await expect(page.locator(STATE)).toContainText(done.outputName ?? '');
	await expectCardText(page);
	await expectNoCanary(page);
	await screenshot(page, 'pruefseite', 'kopie-angelegt', testInfo);

	// The first page of the copy: fetched over WebDAV as the user, rendered in
	// the backend container (the CI instance has no PDF preview provider).
	expect(done.outputFileId).not.toBeNull();
	expect(done.outputName).not.toBeNull();
	const copy = await davGet(who, `${folder}/${done.outputName as string}`);
	expect(new TextDecoder().decode(copy.subarray(0, 5))).toBe('%PDF-');
	expect(new TextDecoder('latin1').decode(copy)).not.toContain(CANARY);
	await showPng(page, renderFirstPage(copy));
	await screenshot(page, 'kopie', 'erste-seite', testInfo);
});

test('Prüfseite: Original geändert (WebDAV-PUT nach review)', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'stale');
	await davFreshFolder(who, folder);
	const jobId = await jobInReview(who, await upload(who, folder, PDF));
	const changed = new Uint8Array([...fixture(PDF), ...new TextEncoder().encode('%changed\n')]);
	await davPut(who, `${folder}/${PDF}`, changed);
	await waitFor(who, jobId, ['stale']);

	await login(page, who);
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator('#pii-review img')).toHaveCount(0);
	await expectCardText(page);
	await screenshot(page, 'pruefseite', 'original-geaendert', testInfo);
	if (isFunctional(testInfo)) {
		expect((await page.request.get(`${reviewPath(jobId)}/page/1`)).status()).toBe(409);
	}
});

test('Prüfseite: Original gelöscht (WebDAV-DELETE), kein Dateiname', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'deleted');
	await davFreshFolder(who, folder);
	const jobId = await jobInReview(who, await upload(who, folder, PDF));
	await davDelete(who, `${folder}/${PDF}`);
	// The status route cannot tell "deleted" from "not allowed" and answers
	// 404 once the file is gone (JobController::show, Recheck::Missing); only
	// the review page shows the initiator cancelled(original_deleted) with 200.
	const status = await jobStatus(who, jobId);
	expect(status.code).toBe(404);
	expect(status.cacheControl).toContain('no-store');

	await login(page, who);
	// 404 until the delete listener has ended the job, then 200.
	await expect.poll(async () => (await page.request.get(reviewPath(jobId))).status()).toBe(200);
	expect(await openReview(page, jobId)).toBe(200);
	const start = await initialState(page);
	expect(start.status).toBe('cancelled');
	expect(start.reason).toBe('original_deleted');
	await expectNoFileName(page);
	await expectCardText(page);
	await screenshot(page, 'pruefseite', 'original-geloescht', testInfo);
});

test('Prüfseite: Download nachträglich gesperrt', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const owner = sharer(testInfo);
	const folder = workFolder(testInfo, 'later-blocked');
	await davFreshFolder(owner, folder);
	const id = await upload(owner, folder, PDF);
	const shared = await share(owner, `${folder}/${PDF}`, { with: who, download: true });
	try {
		const jobId = await jobInReview(who, id);
		await setShareDownload(owner, shared.id, false);

		await login(page, who);
		expect(await openReview(page, jobId)).toBe(200);
		await expect(page.locator('#pii-review img')).toHaveCount(0);
		await expect(page.locator('#pii-placeholder')).toHaveCount(0);
		await expectCardText(page);
		await screenshot(page, 'pruefseite', 'download-gesperrt', testInfo);
		if (isFunctional(testInfo)) {
			expect((await page.request.get(`${reviewPath(jobId)}/page/1`)).status()).toBe(403);
		}
	} finally {
		await unshare(owner, shared.id);
	}
});

// -- refusal and signature notice (plan 02-23) -----------------------------------------

// The files of ci/make_corpus.py --e2e; ci/refusals.sh wrote them before this
// suite runs. Both are made of harmless text, the canary is in neither.
const CORPUS = fileURLToPath(new URL('../out/corpus/', import.meta.url));
const WRONG_TYPE_FILE = 'wrong_pdf_as_docx.docx';
const SIGNED_FILE = 'pdf_signed.pdf';

function corpusFile(name: string): Uint8Array {
	return readFileSync(`${CORPUS}${name}`);
}

test('Prüfseite: Ablehnung mit Grund und Abhilfe (falsch benannte Datei)', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'refused');
	await davFreshFolder(who, folder);
	const id = await upload(who, folder, WRONG_TYPE_FILE, corpusFile(WRONG_TYPE_FILE));
	const answer = await startJob(who, id);
	expect(answer.code).toBe(201);
	expect(answer.jobId).not.toBeNull();
	const jobId = answer.jobId as number;
	// The other ends are targets too, so a wrong one fails by name at once.
	const ended = await waitFor(who, jobId, ['failed', 'review', 'confirm']);
	expect(ended.status).toBe('failed');
	expect(ended.reason).toBe('wrong_type');

	await login(page, who);
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator(`${STATE} .pii-note__title`)).toHaveText(translated(testInfo, 'The content does not match the file type'));
	await expect(page.locator(`${STATE} .pii-note__text`).first()).toHaveText(
		translated(testInfo, 'Save the file again as PDF, DOCX or ODT and analyse that.'),
	);
	await expect(page.locator('#pii-review img')).toHaveCount(0);
	await expect(page.locator('#pii-placeholder')).toHaveCount(0);
	await expectCardText(page);
	await expectNoCanary(page);
	await screenshot(page, 'pruefseite', 'abgelehnt-wrong_type', testInfo);
});

test('Prüfseite: signierte PDF wartet auf die Bestätigung, Fortfahren startet die Analyse', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'signed');
	await davFreshFolder(who, folder);
	const id = await upload(who, folder, SIGNED_FILE, corpusFile(SIGNED_FILE));
	const answer = await startJob(who, id);
	expect(answer.code).toBe(201);
	expect(answer.jobId).not.toBeNull();
	const jobId = answer.jobId as number;
	const waiting = await waitFor(who, jobId, ['confirm', 'review', 'failed']);
	expect(waiting.status).toBe('confirm');
	expect(waiting.signatureConfirmed).toBe(false);

	await login(page, who);
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator(`${STATE} .pii-note__title`)).toHaveText(translated(testInfo, 'The PDF is signed'));
	await expect(page.locator(`${STATE} .pii-note__text`).first()).toHaveText(
		translated(testInfo, 'The signature is lost when redacting. The original stays signed. Continue?'),
	);
	const proceed = page.locator('#pii-confirm');
	const cancel = page.locator('#pii-decline');
	await expect(proceed).toHaveText(translated(testInfo, 'Continue'));
	await expect(cancel).toHaveText(translated(testInfo, 'Cancel'));
	await expect(proceed).toBeEnabled();
	await expect(cancel).toBeEnabled();
	// Nothing of the file is shown before the answer (D-02-04).
	await expect(page.locator('#pii-review img')).toHaveCount(0);
	await expect(page.locator('#pii-placeholder')).toHaveCount(0);
	await expectCardText(page);
	await expectNoCanary(page);

	// Both buttons take the keyboard focus, one Tab apart, in reading order.
	await proceed.focus();
	await expect(proceed).toBeFocused();
	await page.keyboard.press('Tab');
	await expect(cancel).toBeFocused();
	await page.keyboard.press('Shift+Tab');
	await expect(proceed).toBeFocused();
	await screenshot(page, 'pruefseite', 'signatur-bestaetigen', testInfo);

	const confirmRoute = `/review/${jobId}/confirm`;
	const confirmed = page.waitForResponse(
		(response) => new URL(response.url()).pathname.endsWith(confirmRoute) && response.request().method() === 'POST',
		{ timeout: RESPONSE_TIMEOUT },
	);
	await proceed.click();
	expect((await confirmed).status()).toBe(202);
	// Focus moves to the status area, the question is gone (UI-SPEC, Fokuspunkte).
	await expect(page.locator(STATE)).toBeFocused();
	await expect(proceed).toHaveCount(0);
	await expect(cancel).toHaveCount(0);
	// Back in the queue; a fast backend may already be past it.
	const after = await jobStatus(who, jobId);
	expect(after.code).toBe(200);
	expect(['queued', 'analyzing', 'review']).toContain(after.body?.status);

	const done = await waitFor(who, jobId, ['review', 'failed']);
	expect(done.status).toBe('review');
	expect(done.signatureConfirmed).toBe(true);
	// The open page follows by its own polling, without a reload.
	await expect(page.locator('#pii-review img')).toBeVisible({ timeout: 30_000 });
	await expect(page.locator('#pii-placeholder')).toBeEnabled();
	await expectCardText(page);
	await expectNoCanary(page);
	await screenshot(page, 'pruefseite', 'signatur-bestaetigt-bereit', testInfo);
});

// -- not available ---------------------------------------------------------------------

/** The viewer of a job of alice that is not alice: bob in the alice projects, else the project user. */
function viewerOfForeign(testInfo: TestInfo): User {
	const who = projectUser(testInfo);
	return who.name === 'alice' ? users.bob() : who;
}

async function expectUnavailable(page: Page, jobId: number, testInfo: TestInfo, state: string): Promise<void> {
	expect(await openReview(page, jobId)).toBe(404);
	await expectNoFileName(page);
	await expect(page.locator('#pii-review time')).toHaveCount(0);
	await expectCardText(page);
	await screenshot(page, 'pruefseite', state, testInfo);
}

test('Prüfseite nicht verfügbar: fremder Nutzer', async ({ page }, testInfo) => {
	const jobId = await baseJob(users.alice(), testInfo);
	await login(page, viewerOfForeign(testInfo));
	await expectUnavailable(page, jobId, testInfo, 'nicht-verfuegbar-fremd');
	if (isFunctional(testInfo)) {
		// Status and image refuse the stranger as well, without a name.
		const status = await jobStatus(users.bob(), jobId);
		expect(status.code).toBe(404);
		expect((await page.request.get(`${reviewPath(jobId)}/page/1`)).status()).toBe(404);
	}
});

test('Prüfseite nicht verfügbar: Freigabe entzogen', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const owner = sharer(testInfo);
	const folder = workFolder(testInfo, 'revoked');
	await davFreshFolder(owner, folder);
	const id = await upload(owner, folder, PDF);
	const shared = await share(owner, `${folder}/${PDF}`, { with: who, download: true });
	let open = true;
	try {
		const jobId = await jobInReview(who, id);
		await unshare(owner, shared.id);
		open = false;
		await login(page, who);
		await expectUnavailable(page, jobId, testInfo, 'nicht-verfuegbar-freigabe-entzogen');
	} finally {
		if (open) {
			await unshare(owner, shared.id);
		}
	}
});

test('Prüfseite nicht verfügbar: carol nach ACL -read im Gruppenordner', async ({ page }, testInfo) => {
	// carol's language is English; the German and French projects show the
	// same page through "stranger" and "share taken back".
	test.skip(!isEnglish(testInfo), 'carol is an English user');
	const alice = users.alice();
	const carol = users.carol();
	const sub = `pw-${testInfo.project.name}`;
	await davFreshFolder(alice, `Akten/${sub}`);
	// carol reads the file through the group folder, starts and reaches review;
	// then the ACL takes read away from her on that subfolder.
	const jobId = await jobInReview(carol, await upload(alice, `Akten/${sub}`, PDF));
	occ('groupfolders:permissions', String(fileId('GROUP_FOLDER_ID')), '--user', 'carol', sub, '--', '-read');

	await login(page, carol);
	await expectUnavailable(page, jobId, testInfo, 'nicht-verfuegbar-acl');
});

// -- self test of the contrast gate -------------------------------------------

test('Kontrast-Selbsttest: Messung kalibriert, Theme-Bild wird verweigert', async ({ page }, testInfo) => {
	// Calibration (WCAG reference points): the measurement has to be able to
	// fail, otherwise every green ratio above would be worthless.
	expect(contrastRatio('#000000', '#ffffff')).toBeCloseTo(21, 6);
	expect(contrastRatio('#767676', '#ffffff')).toBeGreaterThanOrEqual(4.5);
	expect(contrastRatio('#999999', '#ffffff')).toBeLessThan(4.5);

	// Positive control on the live page: a probe over a background image has
	// to be refused, never measured against an assumed white.
	const who = projectUser(testInfo);
	await login(page, who);
	// login() only waits for the redirect to commit; the new document may still
	// be parsing and document.body can be null. goto waits for the load event.
	await page.goto('/index.php/apps/files/');
	await page.evaluate(() => {
		const probe = document.createElement('div');
		probe.id = 'pii-contrast-probe';
		probe.style.backgroundImage = 'linear-gradient(#ffffff, #000000)';
		const inner = document.createElement('span');
		inner.id = 'pii-contrast-probe-text';
		inner.textContent = 'probe';
		probe.appendChild(inner);
		document.body.appendChild(probe);
	});
	await expect(textContrast(page.locator('#pii-contrast-probe-text'))).rejects.toThrow('background image');
	await page.evaluate(() => document.getElementById('pii-contrast-probe')?.remove());
});
