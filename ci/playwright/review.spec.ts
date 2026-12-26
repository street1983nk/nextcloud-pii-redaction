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
	HINT_TYPES,
	ODT,
	PDF,
	RECT_SCALE,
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
	forgePageImage,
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
	neutralPng,
	occ,
	projectUser,
	publish,
	ready,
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
	translatedPlural,
	unshare,
	upload,
	users,
	waitFor,
	workFolder,
	type Forged,
	type ForgedHint,
	type HintWord,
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
	// Plan 03-08/03-16: the index child failed after the start, a card of its
	// own (03-TEXTS.md Gruppe 5), so its sentences stand in REFUSAL_TEXTS too.
	'index_failed',
	// 04-44: nothing is wrong with the file or the backend, so the general
	// sentence would send the user to the administrators for nothing.
	'storage_full',
	'not_readable',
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
// the project reads; the eight refusals plus protection_broken, index_failed,
// storage_full and not_readable, no more and no fewer
// (test_playwright_contract.py).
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
	index_failed: ['The document could not be read completely', 'Analyse the file again. If it persists, tell your administrators.'],
	storage_full: ['Copy not created', 'There is not enough storage space. Free some up, then analyse the file again.'],
	not_readable: ['The original cannot be read', 'You have no access to it any more, or its storage is not available. Analyse it again once it can be opened.'],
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

// Title and text of the stage lines of the index (03-TEXTS.md Gruppe 4).
const STAGE_TEXTS = {
	indexing: ['Reading the document', 'Text and positions are recorded, including content that is not visible.'],
	reading_images: ['Reading text in images', 'Pages with images take longer.'],
} as const;

/** The status line shows the title and text of its stage, never the fallback line. */
async function expectStageLine(page: Page, testInfo: TestInfo, [title, text]: readonly [string, string]): Promise<void> {
	await expect(page.locator(`${STATE} .pii-line__title`)).toHaveText(translated(testInfo, title));
	await expect(page.locator(`${STATE} .pii-line__text`)).toHaveText(translated(testInfo, text));
	await expect(page.locator(`${STATE} .pii-line__title`)).not.toHaveText(translated(testInfo, 'Analysis is starting'));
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
	// Plan 03-16 (03-TEXTS.md Gruppe 4): the two stages of the index. indexing
	// has no counter (plan 03-13), reading_images counts pages with images.
	{
		state: 'lauf-indexing',
		forged: { status: 'analyzing', stage: 'indexing' },
		check: async (page, testInfo) => {
			await expectStageLine(page, testInfo, STAGE_TEXTS.indexing);
			await expect(page.locator('#pii-review .pii-review__progress')).toHaveCount(0);
		},
	},
	{
		state: 'lauf-reading_images',
		forged: { status: 'analyzing', stage: 'reading_images', pagesDone: 3, pagesTotal: 7 },
		check: async (page, testInfo) => {
			await expectStageLine(page, testInfo, STAGE_TEXTS.reading_images);
			await expect(page.locator('#pii-review [role="progressbar"], #pii-review progress').first()).toBeVisible();
			const counter = page.locator('#pii-review .pii-review__counter');
			await expect(counter).toHaveText(translated(testInfo, '%1$s of %2$s pages with images').replace('%1$s', '3').replace('%2$s', '7'));
			// Not the counter of the page images: here m is not the page count.
			await expect(counter).not.toHaveText(translated(testInfo, '%1$s of %2$s pages').replace('%1$s', '3').replace('%2$s', '7'));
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

// -- content the page image does not show (plan 03-16, D-03-01) ----------------
//
// Forged on the PDF base job like the states above; the real path of hints,
// acknowledgment and refusal is ci/hints.sh (plan 03-15, UI-SPEC readiness
// rule 5). Each state asserts its sentences against the shipped catalogue,
// every word of the closed list included, so a missing key or a dropped row
// fails here instead of passing as a picture.

// The label of each word as released in 03-TEXTS.md Gruppe 3, English source
// = catalogue key; the contract test compares it with hintLabel() in
// php/src/hintWords.ts and with HINT_TYPES of helpers.ts.
const HINT_LABELS: Record<HintWord, string> = {
	offpage_text: 'Text outside the page area',
	invisible_text: 'Invisible text',
	transparent_text: 'Transparent text',
	white_text: 'White text on a white background',
	covered_text: 'Text covered by other content',
	tiny_text: 'Text in tiny print',
	hidden_layer: 'Text on a hidden layer',
	actualtext_differs: 'Stored text differs from the displayed text',
	annotation_text: 'Text in annotations',
	form_field: 'Content of form fields',
	attachment: 'Attached files',
	older_revision: 'Earlier version of the document',
	bookmarks: 'Bookmarks',
	document_properties: 'Document properties such as author or company',
	xmp_metadata: 'Embedded metadata',
	hidden_text: 'Text formatted as hidden',
	unused_header_footer: 'Unused header or footer',
	comments: 'Comments',
	tracked_changes: 'Tracked changes',
	embedded_object: 'Embedded objects',
	alt_text: 'Alternative text of images',
	field_code: 'Field codes',
	hidden_part: 'Document part that is not displayed',
	image_text_ocr: 'Text read from images',
	image_text_unread: 'Images whose text could not be read',
	ocr_low_resolution: 'Images with too low a resolution for reliable reading',
};

// Six hints: with page and area (a jump each), with a page but no area, without
// a page position, over three pages. The second one is the jump target.
const HINTS: ForgedHint[] = [
	{ type: 'white_text', page: 1, rect: [1200, 2000, 6000, 2600], count: 2 },
	{ type: 'covered_text', page: 2, rect: [1500, 4000, 7000, 4800], count: 1 },
	{ type: 'tiny_text', page: 3, rect: [500, 9000, 3000, 9400], count: 4 },
	{ type: 'annotation_text', page: 3, rect: null, count: 2 },
	{ type: 'document_properties', page: null, rect: null, count: 1 },
	{ type: 'image_text_ocr', page: 2, rect: [6000, 1000, 9000, 3000], count: 1 },
];
const JUMP_INDEX = 1;
const HINT_PAGES = 3;
// Every word once, in the order of the closed list, with counts 1 to 3 so both
// plural forms show; no page, so no jump (one picture with the whole list).
const ALL_WORDS: ForgedHint[] = HINT_TYPES.map((type, index) => ({ type, page: null, rect: null, count: (index % 3) + 1 }));

const HINTS_SECTION = '#pii-review .pii-hints';
const ACK_LABEL = 'Not visible content reviewed';
const LOCK_SENTENCE = 'Review the content that is not visible first.';
const REFUSED_REMEDY = 'The content that is not visible has not been reviewed yet. Tick the box and create the copy again.';

function hintsForged(hints: ForgedHint[], hintsAcknowledged = false): Forged {
	return { status: 'review', pagesDone: HINT_PAGES, pagesTotal: HINT_PAGES, hints, hintsAcknowledged };
}

/** The page label of the review page for page n (03-TEXTS.md Gruppe 6). */
function pageLabel(testInfo: TestInfo, shown: number, total: number): string {
	return translated(testInfo, 'Page %1$s of %2$s').replace('%1$s', String(shown)).replace('%2$s', String(total));
}

/**
 * The section shows heading, intro and one row per hint in order: the label
 * of the word, the position (page or none) and the count, each against the
 * catalogue, and a jump exactly on the rows with an area on a page.
 */
async function expectHintRows(page: Page, testInfo: TestInfo, hints: ForgedHint[]): Promise<void> {
	const section = page.locator(HINTS_SECTION);
	await expect(section).toHaveCount(1);
	await expect(section.locator('h3')).toHaveText(translated(testInfo, 'Not visible content'));
	await expect(section.locator('.pii-hints__intro')).toHaveText(
		translated(testInfo, 'The document contains content that the page image does not show. Only its kind and position are listed, never the content itself.'),
	);
	const rows = section.locator('.pii-hints__item');
	await expect(rows).toHaveCount(hints.length);
	for (const [index, hint] of hints.entries()) {
		const row = rows.nth(index);
		await expect(row.locator('.pii-hints__kind')).toHaveText(translated(testInfo, HINT_LABELS[hint.type]));
		await expect(row.locator('.pii-hints__where')).toHaveText(
			hint.page === null ? translated(testInfo, 'No page position') : translated(testInfo, 'Page %s', { sameAsSource: true }).replace('%s', String(hint.page)),
		);
		await expect(row.locator('.pii-hints__count')).toHaveText(translatedPlural(testInfo, '%n occurrence', '%n occurrences', hint.count));
		const jump = row.locator(`#pii-hint-jump-${index}`);
		if (hint.page !== null && hint.rect !== null) {
			await expect(jump).toHaveText(translated(testInfo, 'Show location'));
		} else {
			await expect(jump).toHaveCount(0);
			await expect(row.getByRole('button')).toHaveCount(0);
		}
	}
	await expect(section.getByRole('checkbox', { name: translated(testInfo, ACK_LABEL) })).toHaveCount(1);
}

/** The copy is locked with its sentence while the hints are not acknowledged. */
async function expectCopyLocked(page: Page, testInfo: TestInfo): Promise<void> {
	await expect(page.locator('#pii-placeholder')).toBeDisabled();
	await expect(page.locator('#pii-placeholder-lock')).toHaveText(translated(testInfo, LOCK_SENTENCE));
	await expect(page.locator('#pii-placeholder')).toHaveAttribute('aria-describedby', 'pii-placeholder-lock');
}

/** The picture of one hint state: the section and the copy button in the picture, no canary. */
async function hintShot(page: Page, testInfo: TestInfo, state: string): Promise<void> {
	await expectNoCanary(page);
	await screenshot(page, 'pruefseite', state, testInfo, [page.locator(HINTS_SECTION), page.locator('#pii-placeholder')]);
}

test('Prüfseite: nicht sichtbare Inhalte, Sprung zur Fundstelle, Kenntnisnahme und Ablehnung', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	// Counter-check first: without hints there is no section, no lock sentence,
	// and the copy is free without a tick.
	await forgeState(page, jobId, hintsForged([]));
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator('#pii-placeholder')).toBeVisible();
	await expect(page.locator(HINTS_SECTION)).toHaveCount(0);
	await expect(page.locator('#pii-placeholder-lock')).toHaveCount(0);
	await expect(page.locator('#pii-placeholder')).toBeEnabled();

	// hinweise-liste: six hints, box open, copy locked.
	await page.unrouteAll({ behavior: 'wait' });
	await forgeState(page, jobId, hintsForged(HINTS));
	// Page 2 is a neutral image without content, in a size of its own.
	const pageTwo = await neutralPng(page, 800, 1000);
	await forgePageImage(page, jobId, 2, pageTwo);
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator(STATE)).toBeEmpty();
	await expectHintRows(page, testInfo, HINTS);
	const box = page.locator(HINTS_SECTION).getByRole('checkbox', { name: translated(testInfo, ACK_LABEL) });
	await expect(box).not.toBeChecked();
	await expect(box).toBeEnabled();
	await expectCopyLocked(page, testInfo);
	await expect(page.locator('#pii-review .pii-review__mark')).toHaveCount(0);
	await hintShot(page, testInfo, 'hinweise-liste');

	// hinweise-sprung: the jump of the hint on page 2 shows page 2 with the mark.
	const target = HINTS[JUMP_INDEX];
	const image = page.locator('#pii-review img.pii-review__image');
	const loaded = page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(`/review/${jobId}/page/2`), { timeout: 30_000 });
	await page.locator(`#pii-hint-jump-${JUMP_INDEX}`).click();
	expect((await loaded).status()).toBe(200);
	await expect(image).toHaveAttribute('src', new RegExp(`/review/${jobId}/page/2$`));
	await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.complete && element.naturalWidth === 800)).toBe(true);
	await expect(image).toHaveAttribute('alt', pageLabel(testInfo, 2, HINT_PAGES));
	const caption = page.locator('#pii-review .pii-review__caption');
	await expect(caption).toHaveText(pageLabel(testInfo, 2, HINT_PAGES));
	await expect(caption).toBeFocused();
	const mark = page.locator('#pii-review .pii-review__mark');
	await expect(mark).toHaveCount(1);
	await expect(mark).toBeVisible();
	await expect(mark).toHaveAttribute('aria-label', translated(testInfo, 'Marked location of the hint'));
	await expect(page.locator('#pii-review .pii-review__back')).toHaveText(translated(testInfo, 'Back to page 1'));
	// The mark has to stand out from a page (WCAG 1.4.11, 3:1 for a graphic):
	// against the neutral image of this test and against a white sheet. The
	// page image is never inverted, so this holds in the dark themes too; the
	// mark is two-toned (border plus a ring of the page ground) and one of the
	// two tones has to reach 3:1.
	const tones = await mark.evaluate((element) => {
		const style = getComputedStyle(element);
		return { border: style.borderTopColor, borderWidth: style.borderTopWidth, ring: style.outlineColor, ringWidth: style.outlineWidth, ringStyle: style.outlineStyle };
	});
	expect(Number.parseFloat(tones.borderWidth)).toBeGreaterThanOrEqual(2);
	expect(tones.ringStyle).toBe('solid');
	expect(Number.parseFloat(tones.ringWidth)).toBeGreaterThanOrEqual(2);
	for (const sheet of ['#eeeeee', '#ffffff']) {
		const best = Math.max(contrastRatio(tones.border, sheet), contrastRatio(tones.ring, sheet));
		expect(best, `mark ${tones.border} with ring ${tones.ring} on ${sheet}`).toBeGreaterThanOrEqual(3);
	}
	// The mark sits where the rectangle says: its box in proportion to the
	// image is rect / RECT_SCALE, within 1 percent (plan 03-16).
	const imageBox = await image.boundingBox();
	const markBox = await mark.boundingBox();
	expect(imageBox).not.toBeNull();
	expect(markBox).not.toBeNull();
	const [x0, y0, x1, y1] = target.rect as [number, number, number, number];
	const shown = imageBox as { x: number; y: number; width: number; height: number };
	const marked = markBox as { x: number; y: number; width: number; height: number };
	const measured = [
		(marked.x - shown.x) / shown.width,
		(marked.y - shown.y) / shown.height,
		(marked.x + marked.width - shown.x) / shown.width,
		(marked.y + marked.height - shown.y) / shown.height,
	];
	const wanted = [x0, y0, x1, y1].map((value) => value / RECT_SCALE);
	for (const [index, value] of measured.entries()) {
		expect(Math.abs(value - wanted[index]), `edge ${index} of the mark`).toBeLessThanOrEqual(0.01);
	}
	await expectNoCanary(page);
	await screenshot(page, 'pruefseite', 'hinweise-sprung', testInfo, [image, mark, page.locator('#pii-review .pii-review__back')]);

	// Counter-check of the jump: back to page 1 drops the mark, and the focus
	// returns to the jump of the row.
	await page.locator('#pii-review .pii-review__back').click();
	await expect(mark).toHaveCount(0);
	await expect(image).toHaveAttribute('src', new RegExp(`/review/${jobId}/page/1$`));
	await expect(page.locator(`#pii-hint-jump-${JUMP_INDEX}`)).toBeFocused();

	// hinweise-kenntnisnahme: the tick is stored (forged 200 on hints/seen),
	// the box stays ticked and locked, the copy is free.
	let seen = 0;
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}/hints/seen$`), async (route) => {
		expect(route.request().method()).toBe('POST');
		seen += 1;
		await route.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'private, no-store' }, body: JSON.stringify({ hintsAcknowledged: true }) });
	});
	const stored = page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(`/review/${jobId}/hints/seen`), { timeout: RESPONSE_TIMEOUT });
	await page.locator(HINTS_SECTION).getByText(translated(testInfo, ACK_LABEL), { exact: true }).click();
	expect((await stored).status()).toBe(200);
	expect(seen).toBe(1);
	await expect(box).toBeChecked();
	await expect(box).toBeDisabled();
	await expect(page.locator('#pii-placeholder')).toBeEnabled();
	await expect(page.locator('#pii-placeholder-lock')).toHaveCount(0);
	await expect(page.locator('#pii-placeholder')).not.toHaveAttribute('aria-describedby', /./);
	await hintShot(page, testInfo, 'hinweise-kenntnisnahme');

	// hinweise-abgelaufen-409: the review ended while the page was open (forged
	// 409 on hints/seen). Until the state is here the page advises nothing, then
	// it shows the card of the end and the focus is on it (04-43-REVIEW, IN-05).
	await page.unrouteAll({ behavior: 'wait' });
	await forgeState(page, jobId, hintsForged(HINTS));
	expect(await openReview(page, jobId)).toBe(200);
	await expect(box).toBeEnabled();
	await page.unrouteAll({ behavior: 'wait' });
	await forgeStatus(page, jobId, { status: 'expired', reason: null });
	let answer = (): void => {};
	const held = new Promise<void>((resolve) => {
		answer = resolve;
	});
	await page.route(new RegExp(`/apps/pii_redaction/api/v1/jobs/${jobId}$`), async (route) => {
		await held;
		await route.fallback();
	});
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}/hints/seen$`), async (route) => {
		await route.fulfill({ status: 409, contentType: 'application/json', headers: { 'Cache-Control': 'private, no-store' }, body: JSON.stringify({ status: 'expired' }) });
	});
	const asked = page.waitForRequest((request) => new URL(request.url()).pathname.endsWith(`/api/v1/jobs/${jobId}`), { timeout: RESPONSE_TIMEOUT });
	await page.locator(HINTS_SECTION).getByText(translated(testInfo, ACK_LABEL), { exact: true }).click();
	await asked;
	const tryAgain = page.locator('#pii-review .pii-note__text', { hasText: translated(testInfo, 'The confirmation could not be saved. Try again.') });
	await expect(box).toBeDisabled();
	await expect(tryAgain).toHaveCount(0);
	answer();
	await expect(page.locator(`${STATE} .pii-note__title`)).toHaveText(translated(testInfo, 'This review has expired'));
	await expect(page.locator(STATE)).toBeFocused();
	await expect(tryAgain).toHaveCount(0);
	await expect(page.locator(HINTS_SECTION)).toHaveCount(0);

	// hinweise-gesperrt-409: the box was ticked on an earlier list, the server
	// holds the copy (forged 409 hintsPending) and reports the list as not
	// acknowledged; the card of Gruppe 2 shows, the box opens again.
	await page.unrouteAll({ behavior: 'wait' });
	await forgeState(page, jobId, hintsForged(HINTS, true));
	await forgeStatus(page, jobId, { status: 'review', backendReady: true, pagesDone: HINT_PAGES, pagesTotal: HINT_PAGES, hints: HINTS, hintsAcknowledged: false });
	let requested = 0;
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}/placeholder$`), async (route) => {
		expect(route.request().method()).toBe('POST');
		requested += 1;
		await route.fulfill({ status: 409, contentType: 'application/json', headers: { 'Cache-Control': 'private, no-store' }, body: JSON.stringify({ status: 'review', hintsPending: true }) });
	});
	expect(await openReview(page, jobId)).toBe(200);
	await expect(box).toBeChecked();
	await expect(page.locator('#pii-placeholder')).toBeEnabled();
	const refused = page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(`/review/${jobId}/placeholder`), { timeout: RESPONSE_TIMEOUT });
	await page.locator('#pii-placeholder').click();
	expect((await refused).status()).toBe(409);
	expect(requested).toBe(1);
	const card = page.locator('#pii-review .pii-note__title', { hasText: translated(testInfo, 'Copy not created') });
	await expect(card).toHaveCount(1);
	await expect(card).toHaveText(translated(testInfo, 'Copy not created'));
	await expect(page.locator('#pii-review .pii-note__text', { hasText: translated(testInfo, REFUSED_REMEDY) })).toHaveText(translated(testInfo, REFUSED_REMEDY));
	// Not the general failure of the request: that card would say "try again".
	await expect(page.locator('#pii-review .pii-note__text', { hasText: translated(testInfo, 'The copy could not be requested. Try again.') })).toHaveCount(0);
	await expect(box).not.toBeChecked();
	await expect(box).toBeEnabled();
	await expectCopyLocked(page, testInfo);
	await expectCardText(page);
	await hintShot(page, testInfo, 'hinweise-gesperrt-409');

	// hinweise-alle-woerter: all 26 words in one list, each row against the
	// catalogue; a word the page drops or a missing key fails here.
	await page.unrouteAll({ behavior: 'wait' });
	await forgeState(page, jobId, hintsForged(ALL_WORDS));
	expect(await openReview(page, jobId)).toBe(200);
	expect(ALL_WORDS).toHaveLength(HINT_TYPES.length);
	await expectHintRows(page, testInfo, ALL_WORDS);
	const kinds = page.locator(`${HINTS_SECTION} .pii-hints__kind`);
	await expect(kinds).toHaveCount(HINT_TYPES.length);
	for (const [index, word] of HINT_TYPES.entries()) {
		await expect(kinds.nth(index)).toHaveText(translated(testInfo, HINT_LABELS[word]));
	}
	await expectCopyLocked(page, testInfo);
	await hintShot(page, testInfo, 'hinweise-alle-woerter');
});

/**
 * The box of the mark against the box of the scroller #pii-review: both gaps
 * are at least 0 when the whole mark lies in the view.
 */
async function markInView(page: Page): Promise<{ top: number, bottom: number, scrollTop: number, overflow: number } | null> {
	return page.evaluate(() => {
		const area = document.getElementById('pii-review');
		const element = area?.querySelector('.pii-review__mark');
		if (!(area instanceof HTMLElement) || !(element instanceof HTMLElement)) {
			return null;
		}
		const box = element.getBoundingClientRect();
		const view = area.getBoundingClientRect();
		return {
			top: Math.round(box.top - view.top),
			bottom: Math.round(view.bottom - box.bottom),
			scrollTop: Math.round(area.scrollTop),
			overflow: Math.round(area.scrollHeight - area.clientHeight),
		};
	});
}

/**
 * The jump has to bring the mark into the view, not only the caption: with the
 * focus of the caption alone the browser scrolls #pii-review to its end and
 * the mark stands above the view, so the reader sees a white area (measured on
 * 17.12.2026 at 1280 px: scrollTop at its maximum, the mark outside). At 375 px
 * the page image is too short for the fault to show, so this runs in the wide
 * project only.
 */
test('Prüfseite: der Sprung holt die Markierung ins Sichtfenster', async ({ page }, testInfo) => {
	test.skip(!isFunctional(testInfo), 'the fault needs the wide view, one run is enough');
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	await forgeState(page, jobId, hintsForged(HINTS));
	// A page image taller than the view: the mark of the hint on page 2 lies
	// at 40 to 48 percent of it, well above the end of the scroller.
	const tall = await neutralPng(page, 800, 2400);
	await forgePageImage(page, jobId, 2, tall);
	expect(await openReview(page, jobId)).toBe(200);

	const image = page.locator('#pii-review img.pii-review__image');
	const loaded = page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(`/review/${jobId}/page/2`), { timeout: RESPONSE_TIMEOUT });
	await page.locator(`#pii-hint-jump-${JUMP_INDEX}`).click();
	expect((await loaded).status()).toBe(200);
	await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.complete && element.naturalHeight === 2400)).toBe(true);
	await expect(page.locator('#pii-review .pii-review__mark')).toBeVisible();

	// The check itself: both gaps at least 0, so the whole mark is in the view.
	await expect
		.poll(async () => {
			const seen = await markInView(page);
			return seen !== null && seen.top >= 0 && seen.bottom >= 0;
		})
		.toBe(true);
	const seen = await markInView(page);
	expect(seen, 'the mark and the scroller #pii-review both exist').not.toBeNull();
	const measured = seen as { top: number, bottom: number, scrollTop: number, overflow: number };
	// Without something to scroll the check would hold by itself.
	expect(measured.overflow, 'the review area scrolls at this width').toBeGreaterThan(0);
	expect(measured.top, 'from the top edge of the view to the mark, in px').toBeGreaterThanOrEqual(0);
	expect(measured.bottom, 'from the mark to the bottom edge of the view, in px').toBeGreaterThanOrEqual(0);
	// The caption keeps the focus: the jump stays usable by keyboard.
	await expect(page.locator('#pii-review .pii-review__caption')).toBeFocused();
});

// The three hint rectangles of job 5 of the local instance (pdf_hints_mixed.pdf),
// read from oc_pii_job_hints on 17.12.2026: all three sit on page 1, so the
// jump never changes the page image and the mark has to land in the view from
// the jump itself. offpage_text carries x0 = x1 = 0 and marks the whole line.
const PAGE_ONE_HINTS: ForgedHint[] = [
	{ type: 'offpage_text', page: 1, rect: [0, 2720, 0, 2917], count: 65 },
	{ type: 'invisible_text', page: 1, rect: [1210, 3195, 8765, 3392], count: 72 },
	{ type: 'hidden_layer', page: 1, rect: [1210, 3671, 8474, 3867], count: 70 },
];

/**
 * The case the owner measured by hand on 17.12.2026: every jump button of job
 * 5, and every one of them a second time without the way back. All three
 * hints lie on page 1, so no page image is loaded in between and nothing but
 * the jump can bring the mark into the view; the page image of the job (992
 * by 1404) is taller than the view at 1280 px, so the area really scrolls
 * (scrollTop ran to its maximum of 1222 px before the fix of e38a817, with
 * the mark 111 to 240 px above the view).
 *
 * This runs in the wide project only and takes no picture: the picture helper
 * screenshot() grows the viewport until the whole review area fits, and the
 * fault shows at the real window size only. At 375 px the page image is
 * shorter than the view and the mark lands in it by chance.
 */
test('Prüfseite: jeder Sprung und jeder zweite Sprung holt die Markierung ins Sichtfenster', async ({ page }, testInfo) => {
	test.skip(!isFunctional(testInfo), 'the fault needs the wide view, one run is enough');
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	await forgeState(page, jobId, { status: 'review', pagesDone: 1, pagesTotal: 1, hints: PAGE_ONE_HINTS, hintsAcknowledged: false });
	expect(await openReview(page, jobId)).toBe(200);
	await ready(page);

	const mark = page.locator('#pii-review .pii-review__mark');
	for (const [index, hint] of PAGE_ONE_HINTS.entries()) {
		for (const attempt of ['erster Sprung', 'zweiter Sprung']) {
			// The reader has scrolled to the end of the page before the jump,
			// so a jump that does nothing at all cannot pass here. The second
			// one goes to the same hint, with the mark already drawn.
			await page.evaluate(() => {
				const area = document.getElementById('pii-review');
				if (area instanceof HTMLElement) {
					area.scrollTop = area.scrollHeight;
				}
			});
			await page.locator(`#pii-hint-jump-${index}`).click();
			await expect(mark).toBeVisible();
			await expect
				.poll(async () => {
					const seen = await markInView(page);
					return seen !== null && seen.top >= 0 && seen.bottom >= 0;
				}, { message: `${hint.type}, ${attempt}: the mark lies in the view of #pii-review` })
				.toBe(true);
			const seen = await markInView(page);
			expect(seen, 'the mark and the scroller #pii-review both exist').not.toBeNull();
			const measured = seen as { top: number; bottom: number; scrollTop: number; overflow: number };
			// Without something to scroll the check would hold by itself.
			expect(measured.overflow, `${hint.type}: the review area scrolls at this width`).toBeGreaterThan(0);
			expect(measured.top, `${hint.type}, ${attempt}: from the top edge of the view to the mark, in px`).toBeGreaterThanOrEqual(0);
			expect(measured.bottom, `${hint.type}, ${attempt}: from the mark to the bottom edge of the view, in px`).toBeGreaterThanOrEqual(0);
			await expect(page.locator('#pii-review .pii-review__caption')).toBeFocused();
		}
		await page.locator('#pii-review .pii-review__back').click();
		await expect(mark).toHaveCount(0);
	}
});

// The rectangles of job 5 of the local instance (pdf_hints_mixed.pdf), read
// from oc_pii_job_hints on 17.12.2026: offpage_text carries x0 = x1 = 0 and
// so has no width at all, invisible_text has 7555 of RECT_SCALE (75,55
// Prozent). Both lie on the same page here, so one page image carries both.
const LINE_HINTS: ForgedHint[] = [
	{ type: 'offpage_text', page: 2, rect: [0, 2720, 0, 2917], count: 65 },
	{ type: 'invisible_text', page: 2, rect: [1210, 3195, 8765, 3392], count: 72 },
];

/**
 * The jump of a row, up to the page image of the hint being shown and
 * decoded. No wait for the response: the second jump of a test shows a page
 * the browser already holds, and then there is no request at all.
 */
async function jumpToHint(page: Page, jobId: number, index: number, naturalWidth: number): Promise<void> {
	const image = page.locator('#pii-review img.pii-review__image');
	await page.locator(`#pii-hint-jump-${index}`).click();
	await expect(image).toHaveAttribute('src', new RegExp(`/review/${jobId}/page/2$`));
	await expect.poll(() => image.evaluate((element: HTMLImageElement, wanted: number) => element.complete && element.naturalWidth === wanted, naturalWidth)).toBe(true);
	await expect(page.locator('#pii-review .pii-review__mark')).toBeVisible();
}

/** The mark against the page image: both boxes in device pixels. */
async function markAndImage(page: Page): Promise<{ markLeft: number; markWidth: number; markHeight: number; imageLeft: number; imageWidth: number; imageHeight: number }> {
	const image = page.locator('#pii-review img.pii-review__image');
	const mark = page.locator('#pii-review .pii-review__mark');
	const imageBox = await image.boundingBox();
	const markBox = await mark.boundingBox();
	expect(imageBox, 'the page image has a box').not.toBeNull();
	expect(markBox, 'the mark has a box').not.toBeNull();
	const shown = imageBox as { x: number; width: number; height: number };
	const marked = markBox as { x: number; width: number; height: number };
	return { markLeft: marked.x, markWidth: marked.width, markHeight: marked.height, imageLeft: shown.x, imageWidth: shown.width, imageHeight: shown.height };
}

/**
 * Owner decision of 17.12.2026 ("ganze Zeile markieren"): a hint rectangle
 * without a width of its own marks the whole line at its height instead of
 * standing as the 4 px minimum bar at the left edge of the sheet, where it
 * tells the reader nothing. Measured before the change at the local instance,
 * job 5: the mark of offpage_text was 4 px wide at 375, 768 and 1280 px,
 * while the page image was 343, 720 and 960 px wide.
 *
 * The height stays what the rectangle says, and a rectangle with a width of
 * its own keeps it: the second jump of this test is that counter-check, so a
 * rule that marks every line would fail here.
 */
test('Prüfseite: ein Hinweisrechteck ohne Breite markiert die ganze Zeile', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	await forgeState(page, jobId, { status: 'review', pagesDone: 2, pagesTotal: 2, hints: LINE_HINTS, hintsAcknowledged: false });
	const sheet = await neutralPng(page, 800, 1200);
	await forgePageImage(page, jobId, 2, sheet);
	expect(await openReview(page, jobId)).toBe(200);

	// The degenerate rectangle: the mark spans the page image from edge to
	// edge, within one pixel.
	await jumpToHint(page, jobId, 0, 800);
	const wide = await markAndImage(page);
	expect(Math.abs(wide.markLeft - wide.imageLeft), 'left edge of the mark against the page image, in px').toBeLessThanOrEqual(1);
	expect(Math.abs(wide.markWidth - wide.imageWidth), `width of the mark (${wide.markWidth} px) against the page image (${wide.imageWidth} px)`).toBeLessThanOrEqual(1);
	// The height is the one of the rectangle, unchanged: 2917 - 2720 of
	// RECT_SCALE, within one percent of the page.
	const [, y0, , y1] = LINE_HINTS[0].rect as [number, number, number, number];
	expect(Math.abs(wide.markHeight / wide.imageHeight - (y1 - y0) / RECT_SCALE), 'height of the mark').toBeLessThanOrEqual(0.01);

	// Counter-check: a rectangle with a width of its own is untouched.
	await page.locator('#pii-review .pii-review__back').click();
	await expect(page.locator('#pii-review .pii-review__mark')).toHaveCount(0);
	await jumpToHint(page, jobId, 1, 800);
	const narrow = await markAndImage(page);
	const [x0, , x1] = LINE_HINTS[1].rect as [number, number, number, number];
	expect(Math.abs(narrow.markWidth / narrow.imageWidth - (x1 - x0) / RECT_SCALE), `width of the mark (${narrow.markWidth} px) against the rectangle`).toBeLessThanOrEqual(0.01);
	expect(Math.abs(narrow.markLeft - narrow.imageLeft - (x0 / RECT_SCALE) * narrow.imageWidth), 'left edge of the mark against the rectangle, in px').toBeLessThanOrEqual(2);
	// It stays clearly narrower than the page, so the two cases never mix.
	expect(narrow.markWidth, 'the narrow mark is not the whole line').toBeLessThan(narrow.imageWidth - 10);
});

/**
 * Owner decision of 17.12.2026 ("sofort beheben"): the review page is
 * rendered straight into #content (RENDER_AS_USER), and #content of Nextcloud
 * is a flex container. Without flex: 1 1 0 and min-width: 0 the page is a
 * flex item of flex: 0 1 auto and min-width: auto, so it is sized from its
 * own content and never grows. Measured before the change at the local
 * instance, 1280 px: #content was 1264 px wide and the page stopped at
 * 1008 px, the rest of the window stayed theme background; at 375 and 768 px
 * the window was narrower than that, so the fault did not show there.
 *
 * The second half of the same rule holds the page image in its frame at every
 * width: min-width: 0 lets the page shrink to the width it is given.
 */
test('Prüfseite: der Inhaltsbereich nutzt die Breite, das Seitenbild bleibt im Rahmen', async ({ page }, testInfo) => {
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	await forgeState(page, jobId, { status: 'review', pagesDone: 1, pagesTotal: 1 });
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator('#pii-review img.pii-review__image')).toBeVisible();
	await ready(page);

	const measured = await page.evaluate(() => {
		const area = document.getElementById('pii-review');
		const content = document.getElementById('content');
		const frame = area?.querySelector('.pii-review__frame');
		const image = area?.querySelector('img.pii-review__image');
		if (!(area instanceof HTMLElement) || !(content instanceof HTMLElement) || !(frame instanceof HTMLElement) || !(image instanceof HTMLImageElement)) {
			return null;
		}
		const areaBox = area.getBoundingClientRect();
		const contentBox = content.getBoundingClientRect();
		return {
			window: window.innerWidth,
			contentWidth: Math.round(contentBox.width),
			areaWidth: Math.round(areaBox.width),
			unused: Math.round(contentBox.right - areaBox.right),
			imagePastFrame: Math.round(image.getBoundingClientRect().right - frame.getBoundingClientRect().right),
			horizontalScroll: Math.round(area.scrollWidth - area.clientWidth),
		};
	});
	expect(measured, 'the review area, #content, the frame and the page image all exist').not.toBeNull();
	const seen = measured as { window: number; contentWidth: number; areaWidth: number; unused: number; imagePastFrame: number; horizontalScroll: number };
	expect(seen.window, 'the project runs at its own width').toBe(testInfo.project.use.viewport?.width);
	// The page takes the width #content gives it, to the pixel.
	expect(seen.unused, `theme background right of the page at ${seen.window} px, in px`).toBeLessThanOrEqual(1);
	expect(seen.areaWidth, 'width of the page against #content, in px').toBeGreaterThanOrEqual(seen.contentWidth - 1);
	// And the page image keeps to its frame at the same time.
	expect(seen.imagePastFrame, 'page image past the right edge of its frame, in px').toBeLessThanOrEqual(0);
	expect(seen.horizontalScroll, 'sideways scrolling of the review area, in px').toBeLessThanOrEqual(0);
});

// The states of a job that is still running, plus the two ends: every one of
// them shows the state region, most of them the card or the line, three of
// them the progress bar. The review state is the control of the group, it is
// the only one the width test above covers.
const WIDTH_STATES: { state: string; forged: Forged }[] = [
	{ state: 'warteschlange', forged: { status: 'queued', stage: 'waiting', ahead: 0 } },
	{ state: 'warteschlange-vor', forged: { status: 'queued', stage: 'waiting', ahead: 3 } },
	{ state: 'analyse-start', forged: { status: 'analyzing', stage: null } },
	{ state: 'analyse-pruefung', forged: { status: 'analyzing', stage: 'checking' } },
	{ state: 'analyse-umwandlung', forged: { status: 'analyzing', stage: 'converting' } },
	{ state: 'analyse-seitenbild', forged: { status: 'analyzing', stage: 'rendering' } },
	{ state: 'analyse-lesen', forged: { status: 'analyzing', stage: 'indexing' } },
	{ state: 'analyse-bildtext', forged: { status: 'analyzing', stage: 'reading_images', pagesDone: 1, pagesTotal: 4 } },
	{ state: 'bestaetigung', forged: { status: 'confirm' } },
	{ state: 'kopie-laeuft', forged: { status: 'applying', pagesDone: 3, pagesTotal: 9 } },
	{ state: 'fehlschlag', forged: { status: 'failed', reason: 'backend_unavailable' } },
	{ state: 'pruefung', forged: { status: 'review', pagesDone: 1, pagesTotal: 1 } },
];

/**
 * The width of the review page per state, measured against the rule the page
 * itself carries: the area #pii-review takes the whole width of #content, and
 * the column inside it takes the width the area leaves after its padding, up
 * to the max-width of the column (960 px, the reading width of the UI-SPEC).
 *
 * Measured before the flex rule of php/css/review.css, at 1280 px: the area
 * was sized from its own content in every running state, 278 to 450 px wide
 * in a #content of 1264 px, so the card and the progress bar stood in a
 * narrow column at the left edge. The review state hid the fault, because its
 * page image made the content wide by itself. Nothing here forges a page
 * image or a hint: each state is the page as the server renders it.
 *
 * Runs in the wide project only: at 375 and 768 px the window is narrower
 * than the column cap, so every state fills the width by itself and the fault
 * cannot show.
 */
test('Prüfseite: jeder Laufzustand nutzt die Breite', async ({ page }, testInfo) => {
	test.skip(!isFunctional(testInfo), 'the fault needs a window wider than the reading column');
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);

	for (const { state, forged } of WIDTH_STATES) {
		await page.unrouteAll({ behavior: 'wait' });
		await forgeState(page, jobId, forged);
		expect(await openReview(page, jobId), `the review page of the state ${state}`).toBe(200);
		await ready(page);

		const measured = await page.evaluate(() => {
			const area = document.getElementById('pii-review');
			const content = document.getElementById('content');
			const column = area?.querySelector('.pii-review__column');
			const region = document.getElementById('pii-review-state');
			if (!(area instanceof HTMLElement) || !(content instanceof HTMLElement) || !(column instanceof HTMLElement) || !(region instanceof HTMLElement)) {
				return null;
			}
			const style = getComputedStyle(area);
			const inner = area.clientWidth - Number.parseFloat(style.paddingLeft) - Number.parseFloat(style.paddingRight);
			const cap = Number.parseFloat(getComputedStyle(column).maxWidth);
			const progress = area.querySelector('.pii-review__progress');
			return {
				window: window.innerWidth,
				contentWidth: Math.round(content.getBoundingClientRect().width),
				areaWidth: Math.round(area.getBoundingClientRect().width),
				unused: Math.round(content.getBoundingClientRect().right - area.getBoundingClientRect().right),
				columnWidth: Math.round(column.getBoundingClientRect().width),
				wantedColumn: Math.round(Math.min(cap, inner)),
				regionWidth: Math.round(region.getBoundingClientRect().width),
				progressWidth: progress === null ? null : Math.round(progress.getBoundingClientRect().width),
				horizontalScroll: Math.round(area.scrollWidth - area.clientWidth),
			};
		});
		expect(measured, `the review area, #content, the column and the state region of ${state} all exist`).not.toBeNull();
		const seen = measured as { window: number; contentWidth: number; areaWidth: number; unused: number; columnWidth: number; wantedColumn: number; regionWidth: number; progressWidth: number | null; horizontalScroll: number };
		expect(seen.window, 'the project runs at its own width').toBe(testInfo.project.use.viewport?.width);
		// The area takes the width #content gives it, in this state too.
		expect(seen.unused, `${state}: theme background right of the page at ${seen.window} px, in px`).toBeLessThanOrEqual(1);
		expect(seen.areaWidth, `${state}: width of the page against #content, in px`).toBeGreaterThanOrEqual(seen.contentWidth - 1);
		// And the column reaches its reading width instead of hugging the card.
		expect(seen.wantedColumn, `${state}: the window is wider than the reading column`).toBeGreaterThan(0);
		expect(Math.abs(seen.columnWidth - seen.wantedColumn), `${state}: column ${seen.columnWidth} px against the width the area leaves (${seen.wantedColumn} px)`).toBeLessThanOrEqual(1);
		// What the state shows stands on that column, not in a narrow strip.
		expect(seen.regionWidth, `${state}: width of the state region against the column, in px`).toBeGreaterThanOrEqual(seen.columnWidth - 1);
		if (seen.progressWidth !== null) {
			expect(seen.progressWidth, `${state}: width of the progress bar against the column, in px`).toBeGreaterThanOrEqual(seen.columnWidth - 1);
		}
		expect(seen.horizontalScroll, `${state}: sideways scrolling of the review area, in px`).toBeLessThanOrEqual(0);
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

test('Prüfseite: ein anderer Tab hat die Kopie schon angefordert', async ({ page }, testInfo) => {
	test.skip(!isFunctional(testInfo), 'one functional run is enough');
	const who = projectUser(testInfo);
	const folder = workFolder(testInfo, 'second-tab');
	await davFreshFolder(who, folder);
	const jobId = await jobInReview(who, await upload(who, folder, PDF));
	await login(page, who);
	expect(await openReview(page, jobId)).toBe(200);
	await expect(page.locator('#pii-placeholder')).toBeEnabled();

	// The page does not poll in review, so it does not know about this one.
	await publish(who, jobId);
	const refused = page.waitForResponse((response) => new URL(response.url()).pathname.endsWith(`/review/${jobId}/placeholder`), { timeout: RESPONSE_TIMEOUT });
	await page.locator('#pii-placeholder').click();
	expect((await refused).status()).toBe(409);

	// The state of now, not the advice to try again.
	await expect(page.locator(`${STATE} .pii-note__title`)).toHaveText(translated(testInfo, 'Copy created'));
	await expect(page.locator('#pii-placeholder')).toHaveCount(0);
	await expect(page.locator('#pii-review .pii-note__text', { hasText: translated(testInfo, 'The copy could not be requested. Try again.') })).toHaveCount(0);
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

/**
 * The job ended while the page asked about the signature (forged 409), and the
 * first look at the state fails: the page says that it tries again, so it has
 * to, although confirm itself is not polled (second review of 04-43, N-IN-03).
 */
test('Prüfseite: in der Rückfrage wird ein gescheiterter Abruf wiederholt', async ({ page }, testInfo) => {
	test.skip(!isFunctional(testInfo), 'one project is enough, nothing here depends on the width');
	const who = projectUser(testInfo);
	const jobId = await baseJob(who, testInfo);
	await login(page, who);
	await forgeState(page, jobId, { status: 'confirm' });
	expect(await openReview(page, jobId)).toBe(200);
	const proceed = page.locator('#pii-confirm');
	await expect(proceed).toBeEnabled();

	await page.unrouteAll({ behavior: 'wait' });
	await forgeStatus(page, jobId, { status: 'cancelled', reason: 'original_deleted' });
	let asked = 0;
	await page.route(new RegExp(`/apps/pii_redaction/api/v1/jobs/${jobId}$`), async (route) => {
		asked += 1;
		if (asked === 1) {
			await route.fulfill({ status: 500, contentType: 'application/json', body: '{}' });
			return;
		}
		await route.fallback();
	});
	await page.route(new RegExp(`/apps/pii_redaction/review/${jobId}/confirm$`), async (route) => {
		await route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ status: 'cancelled' }) });
	});
	await proceed.click();

	await expect(page.getByText(translated(testInfo, 'Status not updated. Retrying.'))).toBeVisible();
	await expect(proceed).toHaveCount(0, { timeout: RESPONSE_TIMEOUT });
	await expect(page.getByText(translated(testInfo, 'Status not updated. Retrying.'))).toHaveCount(0);
	expect(asked).toBe(2);
	await page.unrouteAll({ behavior: 'wait' });
});
