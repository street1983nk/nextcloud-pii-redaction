/**
 * SPDX-FileCopyrightText: 2026 Khaled Cherif
 * SPDX-License-Identifier: AGPL-3.0-or-later
 */
import { t } from '@nextcloud/l10n'

/**
 * The closed list of hint words (HintType), in the order of
 * backend/src/pii_redaction_backend/index/model.py and php/lib/Model/HintType.php
 * (plan 03-02, 03-08). A word the page does not know is dropped, never shown.
 */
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
] as const

export type HintType = typeof HINT_TYPES[number]

/** The denominator of a hint rectangle (RECT_SCALE of index/model.py). */
export const RECT_SCALE = 10000

export type Hint = {
	type: HintType
	page: number | null
	rect: [number, number, number, number] | null
	count: number
}

export function isHintType(value: unknown): value is HintType {
	return typeof value === 'string' && (HINT_TYPES as readonly string[]).includes(value)
}

/**
 * The label of each word (03-TEXTS.md Gruppe 3). The Record over HintType
 * makes a missing word a type error instead of a fallback text.
 */
export function hintLabel(type: HintType): string {
	const labels: Record<HintType, string> = {
		offpage_text: t('pii_redaction', 'Text outside the page area'),
		invisible_text: t('pii_redaction', 'Invisible text'),
		transparent_text: t('pii_redaction', 'Transparent text'),
		white_text: t('pii_redaction', 'White text on a white background'),
		covered_text: t('pii_redaction', 'Text covered by other content'),
		tiny_text: t('pii_redaction', 'Text in tiny print'),
		hidden_layer: t('pii_redaction', 'Text on a hidden layer'),
		actualtext_differs: t('pii_redaction', 'Stored text differs from the displayed text'),
		annotation_text: t('pii_redaction', 'Text in annotations'),
		form_field: t('pii_redaction', 'Content of form fields'),
		attachment: t('pii_redaction', 'Attached files'),
		older_revision: t('pii_redaction', 'Earlier version of the document'),
		bookmarks: t('pii_redaction', 'Bookmarks'),
		document_properties: t('pii_redaction', 'Document properties such as author or company'),
		xmp_metadata: t('pii_redaction', 'Embedded metadata'),
		hidden_text: t('pii_redaction', 'Text formatted as hidden'),
		unused_header_footer: t('pii_redaction', 'Unused header or footer'),
		comments: t('pii_redaction', 'Comments'),
		tracked_changes: t('pii_redaction', 'Tracked changes'),
		embedded_object: t('pii_redaction', 'Embedded objects'),
		alt_text: t('pii_redaction', 'Alternative text of images'),
		field_code: t('pii_redaction', 'Field codes'),
		hidden_part: t('pii_redaction', 'Document part that is not displayed'),
		image_text_ocr: t('pii_redaction', 'Text read from images'),
		image_text_unread: t('pii_redaction', 'Images whose text could not be read'),
		ocr_low_resolution: t('pii_redaction', 'Images with too low a resolution for reliable reading'),
	}
	return labels[type]
}

function wholeNumber(value: unknown, min: number, max: number): number | null {
	return typeof value === 'number' && Number.isInteger(value) && value >= min && value <= max ? value : null
}

/**
 * The hints of the status answer or the start state. Every entry that is not
 * exactly a known word with a page or null, a rectangle of four whole numbers
 * in 0..RECT_SCALE or null, and a count of at least 1 is dropped (T-03-24).
 */
export function parseHints(value: unknown): Hint[] {
	if (!Array.isArray(value)) {
		return []
	}
	const hints: Hint[] = []
	for (const entry of value) {
		if (entry === null || typeof entry !== 'object') {
			continue
		}
		const raw = entry as Record<string, unknown>
		if (!isHintType(raw.type)) {
			continue
		}
		const count = wholeNumber(raw.count, 1, Number.MAX_SAFE_INTEGER)
		const page = raw.page === null ? null : wholeNumber(raw.page, 1, Number.MAX_SAFE_INTEGER)
		if (count === null || (raw.page !== null && page === null)) {
			continue
		}
		let rect: Hint['rect'] = null
		if (raw.rect !== null) {
			const values = Array.isArray(raw.rect) ? raw.rect.map((v) => wholeNumber(v, 0, RECT_SCALE)) : []
			if (values.length !== 4 || values.some((v) => v === null) || page === null) {
				continue
			}
			const [x0, y0, x1, y1] = values as number[]
			if (x0 > x1 || y0 > y1) {
				continue
			}
			rect = [x0, y0, x1, y1]
		}
		hints.push({ type: raw.type, page, rect, count })
	}
	return hints
}
