<!--
  - SPDX-FileCopyrightText: 2026 Khaled Cherif
  - SPDX-License-Identifier: AGPL-3.0-or-later
-->
<template>
	<div class="pii-review__column">
		<h2 class="pii-review__name">
			{{ heading }}
		</h2>
		<p v-if="showMeta" class="pii-review__meta">
			{{ startedParts[0] }}<time :datetime="createdIso">{{ createdText }}</time>{{ startedParts[1] }}
		</p>

		<div id="pii-review-state"
			ref="stateRegion"
			class="pii-review__state"
			role="status"
			aria-live="polite"
			tabindex="-1">
			<div v-if="line" class="pii-review__line">
				<NcLoadingIcon :size="20" aria-hidden="true" />
				<div>
					<p class="pii-line__title">
						{{ line.title }}
					</p>
					<p class="pii-line__text">
						{{ line.text }}
					</p>
				</div>
			</div>
			<NcNoteCard v-else-if="card" :type="card.type">
				<p class="pii-note__title">
					{{ card.title }}
				</p>
				<p v-if="card.text" class="pii-note__text">
					{{ card.text }}
				</p>
				<p v-if="card.link" class="pii-note__text">
					<a class="pii-review__link" :href="card.link.href">{{ card.link.label }}</a>
				</p>
			</NcNoteCard>
		</div>

		<div v-if="line && progress !== null" class="pii-review__progress">
			<NcProgressBar size="medium" :value="progress" :aria-label="line.title" />
			<p class="pii-review__counter">
				{{ counterText }}
			</p>
		</div>

		<template v-if="isConfirm">
			<div class="pii-review__actions">
				<NcButton id="pii-confirm"
					variant="primary"
					:disabled="deciding !== null"
					@click="decide('confirm')">
					<template v-if="deciding === 'confirm'" #icon>
						<NcLoadingIcon :size="20" />
					</template>
					{{ deciding === 'confirm' ? t('pii_redaction', 'Saving…') : t('pii_redaction', 'Continue') }}
				</NcButton>
				<NcButton id="pii-decline"
					variant="secondary"
					:disabled="deciding !== null"
					@click="decide('decline')">
					<template v-if="deciding === 'decline'" #icon>
						<NcLoadingIcon :size="20" />
					</template>
					{{ deciding === 'decline' ? t('pii_redaction', 'Saving…') : t('pii_redaction', 'Cancel') }}
				</NcButton>
			</div>

			<NcNoteCard v-if="decideFailed" type="error" show-alert>
				<p class="pii-note__text">
					{{ t('pii_redaction', 'The answer could not be saved. Try again.') }}
				</p>
			</NcNoteCard>
		</template>

		<NcNoteCard v-if="pollFailed && !sessionExpired" type="warning">
			<p class="pii-note__text">
				{{ t('pii_redaction', 'Status not updated. Retrying.') }}
			</p>
		</NcNoteCard>

		<NcNoteCard v-if="sessionExpired" type="warning">
			<p class="pii-note__text">
				{{ t('pii_redaction', 'Your session has expired. Reload the page.') }}
			</p>
			<NcButton variant="secondary" @click="reloadPage">
				{{ t('pii_redaction', 'Reload page') }}
			</NcButton>
		</NcNoteCard>

		<NcNoteCard v-if="backendWarning" type="warning">
			<p class="pii-note__title">
				{{ t('pii_redaction', 'PII Redaction is not ready') }}
			</p>
			<p class="pii-note__text">
				{{ t('pii_redaction', 'The job waits and continues afterwards.') }}
			</p>
		</NcNoteCard>

		<template v-if="isReady">
			<NcNoteCard type="info">
				<p class="pii-note__title">
					{{ t('pii_redaction', 'Preview without detection') }}
				</p>
				<p class="pii-note__text">
					{{ t('pii_redaction', 'No search for personal data yet. The copy contains nothing from the original.') }}
				</p>
			</NcNoteCard>

			<NcNoteCard v-if="job.macrosRemoved" type="info">
				<p class="pii-note__text">
					{{ t('pii_redaction', 'Macros were removed for the analysis. The original stays unchanged.') }}
				</p>
			</NcNoteCard>

			<!-- L-02-07: an owner-protected PDF loses its print, copy and change
			restrictions in the copy (D-02-10). The macro note above can never show
			at the same time: owner_protection_dropped is set for PDF only, macros
			are removed for DOCX and ODT only (runner.py:478-486). -->
			<NcNoteCard v-if="job.ownerProtectionDropped" type="info">
				<p class="pii-note__text">
					{{ t('pii_redaction', 'The copy does not carry the print, copy and change restrictions of the original. Set them again in the copy before handing it out. The original stays unchanged.') }}
				</p>
			</NcNoteCard>

			<!-- D-03-01: content the page image does not show, kind, position and
			count only, never the content itself (T-03-05, T-03-24). -->
			<section v-if="hints.length > 0" class="pii-hints" aria-labelledby="pii-hints-heading">
				<h3 id="pii-hints-heading" class="pii-hints__heading">
					{{ t('pii_redaction', 'Not visible content') }}
				</h3>
				<p class="pii-hints__intro">
					{{ t('pii_redaction', 'The document contains content that the page image does not show. Only its kind and position are listed, never the content itself.') }}
				</p>
				<ul class="pii-hints__list">
					<li v-for="(hint, index) in hints" :key="index" class="pii-hints__item">
						<span class="pii-hints__kind">{{ hintLabel(hint.type) }}</span>
						<span class="pii-hints__where">{{ hintPlace(hint) }}</span>
						<span class="pii-hints__count">{{ n('pii_redaction', '%n occurrence', '%n occurrences', hint.count) }}</span>
						<NcButton v-if="canJump(hint)"
							:id="'pii-hint-jump-' + index"
							variant="secondary"
							@click="jumpTo(index)">
							{{ t('pii_redaction', 'Show location') }}
						</NcButton>
					</li>
				</ul>
				<NcCheckboxRadioSwitch class="pii-hints__ack"
					:model-value="hintsAcknowledged || acknowledging"
					:disabled="hintsAcknowledged || acknowledging"
					@update:model-value="acknowledge">
					{{ t('pii_redaction', 'Not visible content reviewed') }}
				</NcCheckboxRadioSwitch>
				<NcNoteCard v-if="ackFailed" type="error" show-alert>
					<p class="pii-note__text">
						{{ t('pii_redaction', 'The confirmation could not be saved. Try again.') }}
					</p>
				</NcNoteCard>
			</section>

			<p v-if="copyLocked" id="pii-placeholder-lock" class="pii-hints__lock">
				{{ t('pii_redaction', 'Review the content that is not visible first.') }}
			</p>
			<div class="pii-review__actions">
				<NcButton id="pii-placeholder"
					variant="primary"
					:disabled="posting || !job.backendReady || copyLocked"
					:aria-describedby="copyLocked ? 'pii-placeholder-lock' : undefined"
					@click="requestCopy">
					<template v-if="posting" #icon>
						<NcLoadingIcon :size="20" />
					</template>
					{{ posting ? t('pii_redaction', 'Creating…') : t('pii_redaction', 'Create placeholder copy') }}
				</NcButton>
				<NcButton variant="tertiary" :href="fileLink">
					{{ t('pii_redaction', 'Show in Files') }}
				</NcButton>
			</div>

			<NcNoteCard v-if="postFailed" type="error" show-alert>
				<p class="pii-note__text">
					{{ t('pii_redaction', 'The copy could not be requested. Try again.') }}
				</p>
			</NcNoteCard>

			<NcNoteCard v-if="hintsRefused" type="error" show-alert>
				<p class="pii-note__title">
					{{ t('pii_redaction', 'Copy not created') }}
				</p>
				<p class="pii-note__text">
					{{ t('pii_redaction', 'The content that is not visible has not been reviewed yet. Tick the box and create the copy again.') }}
				</p>
			</NcNoteCard>

			<NcNoteCard v-if="imageFailed" type="warning">
				<p class="pii-note__title">
					{{ t('pii_redaction', 'Page %s cannot be loaded').replace('%s', String(shownPage)) }}
				</p>
				<p class="pii-note__text">
					{{ t('pii_redaction', 'Load it again. If it persists, tell your administrators.') }}
				</p>
				<NcButton variant="secondary" @click="retryImage">
					{{ t('pii_redaction', 'Load again') }}
				</NcButton>
				<NcButton v-if="shownPage !== 1"
					variant="tertiary"
					@click="backToFirst">
					{{ t('pii_redaction', 'Back to page 1') }}
				</NcButton>
			</NcNoteCard>

			<figure v-else-if="job.backendReady"
				class="pii-review__page"
				:aria-busy="imageLoading ? 'true' : 'false'">
				<div class="pii-review__frame">
					<div v-if="imageLoading" class="pii-review__loading" :style="frameStyle">
						<NcLoadingIcon :size="32" />
					</div>
					<div class="pii-review__sheet">
						<img :key="imageSrc"
							class="pii-review__image"
							:class="{ 'pii-review__image--loading': imageLoading }"
							:src="imageSrc"
							:width="shownPage === 1 ? imageWidth : undefined"
							:height="shownPage === 1 ? imageHeight : undefined"
							:alt="pageLabel"
							decoding="async"
							@load="onImageLoad"
							@error="onImageError">
						<div v-if="markStyle !== null && !imageLoading"
							ref="markRegion"
							class="pii-review__mark"
							role="img"
							:aria-label="t('pii_redaction', 'Marked location of the hint')"
							:style="markStyle" />
					</div>
				</div>
				<figcaption ref="captionRegion" class="pii-review__caption" tabindex="-1">
					{{ pageLabel }}
				</figcaption>
				<NcButton v-if="shownPage !== 1 || mark !== null"
					class="pii-review__back"
					variant="tertiary"
					@click="backToFirst">
					{{ t('pii_redaction', 'Back to page 1') }}
				</NcButton>
			</figure>
		</template>
	</div>
</template>

<script setup lang="ts">
import axios from '@nextcloud/axios'
import { getCanonicalLocale, n, t } from '@nextcloud/l10n'
import { generateUrl } from '@nextcloud/router'
import NcButton from '@nextcloud/vue/components/NcButton'
import NcCheckboxRadioSwitch from '@nextcloud/vue/components/NcCheckboxRadioSwitch'
import NcLoadingIcon from '@nextcloud/vue/components/NcLoadingIcon'
import NcNoteCard from '@nextcloud/vue/components/NcNoteCard'
import NcProgressBar from '@nextcloud/vue/components/NcProgressBar'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { type Hint, hintLabel, parseHints, RECT_SCALE } from './hintWords'

type Job = {
	status: string
	stage: string | null
	reason: string | null
	ahead: number | null
	pagesDone: number | null
	pagesTotal: number | null
	backendReady: boolean
	outputFileId: number | null
	outputName: string | null
	macrosRemoved: boolean
	signatureConfirmed: boolean
	ownerProtectionDropped: boolean
}

type Card = {
	type: 'success' | 'info' | 'warning' | 'error'
	title: string
	text: string
	link: { href: string, label: string } | null
}

const props = defineProps({
	initial: { type: Object, required: true },
})

// UI-SPEC Fläche 2, Abfrage: every 3 s while open, back off on failures.
const POLL_MS = 3000
const BACKOFF_MS = [3000, 6000, 12000, 30000]
// confirm is open (the job is not over) but waits for the user, not for the
// backend: the page does not poll then (D-02-04).
const OPEN = ['queued', 'analyzing', 'approved', 'applying', 'verified', 'confirm']
const COPYING = ['approved', 'applying', 'verified']

const start = props.initial as Record<string, unknown>

function int(value: unknown): number | null {
	return typeof value === 'number' && Number.isInteger(value) && value >= 0 ? value : null
}

function text(value: unknown): string | null {
	return typeof value === 'string' && value !== '' ? value : null
}

const jobId = int(start.jobId) ?? 0
const fileId = int(start.fileId) ?? 0
const createdAt = int(start.createdAt)
const image = (start.image ?? null) as { width?: unknown, height?: unknown } | null
const imageWidth = int(image?.width) ?? undefined
const imageHeight = int(image?.height) ?? undefined
const startName = text(start.fileName)

const job = reactive<Job>({
	status: text(start.status) ?? '',
	stage: text(start.stage),
	reason: text(start.reason),
	ahead: int(start.ahead),
	pagesDone: int(start.pagesDone),
	pagesTotal: int(start.pagesTotal),
	backendReady: start.backendReady === true,
	outputFileId: int(start.outputFileId),
	outputName: text(start.outputName),
	macrosRemoved: start.macrosRemoved === true,
	signatureConfirmed: start.signatureConfirmed === true,
	ownerProtectionDropped: start.ownerProtectionDropped === true,
})

const unavailable = ref(start.state === 'unavailable' || jobId === 0)
const blocked = ref(start.state === 'blocked' || start.recheck === 'download_blocked')
const pollFailed = ref(false)
const sessionExpired = ref(false)
const posting = ref(false)
const postFailed = ref(false)
const deciding = ref<'confirm' | 'decline' | null>(null)
const decideFailed = ref(false)
const imageFailed = ref(false)
const imageLoading = ref(true)
const imageRetry = ref(0)
const stateRegion = ref<HTMLElement | null>(null)
const captionRegion = ref<HTMLElement | null>(null)
const markRegion = ref<HTMLElement | null>(null)
// Plan 03-10 (D-03-01): the hints, their acknowledgment and the shown page.
const hints = ref<Hint[]>(parseHints(start.hints))
const hintsAcknowledged = ref(start.hintsAcknowledged === true)
const acknowledging = ref(false)
const ackFailed = ref(false)
const hintsRefused = ref(false)
const shownPage = ref(1)
const mark = ref<Hint['rect']>(null)
const lastJump = ref<number | null>(null)
// Width and height of pages beyond 1, read from the loaded image (the size
// of page 1 comes from the server).
const naturalSize = reactive<Record<number, { width: number, height: number }>>({})

let timer: ReturnType<typeof setTimeout> | null = null
let failures = 0
let stopped = false
/** Counts the changes the user makes, see change(). */
let changes = 0

const isOpen = computed(() => !unavailable.value && !blocked.value && OPEN.includes(job.status))
const isReady = computed(() => !unavailable.value && !blocked.value && job.status === 'review')
const isConfirm = computed(() => isOpen.value && job.status === 'confirm')
const copyLocked = computed(() => hints.value.length > 0 && !hintsAcknowledged.value)
const nameVisible = computed(() => !unavailable.value && job.status !== 'cancelled' && job.reason !== 'not_readable' && startName !== null)
const heading = computed(() => nameVisible.value ? startName as string : t('pii_redaction', 'Review'))
const showMeta = computed(() => !unavailable.value && createdAt !== null)
const backendWarning = computed(() => !job.backendReady && (isOpen.value || isReady.value))

const startedParts = computed(() => {
	const parts = t('pii_redaction', 'Started on %s').split('%s')
	return [parts[0] ?? '', parts.slice(1).join('')]
})
const createdIso = computed(() => createdAt === null ? '' : new Date(createdAt * 1000).toISOString())
const createdText = computed(() => createdAt === null
	? ''
	: new Intl.DateTimeFormat(getCanonicalLocale(), { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(createdAt * 1000)))

const fileLink = computed(() => generateUrl('/f/{fileId}', { fileId }))
const filesLink = computed(() => generateUrl('/apps/files/'))

/** The status line of a waiting or running job, or null. */
const line = computed<{ title: string, text: string } | null>(() => {
	if (!isOpen.value || job.status === 'confirm') {
		return null
	}
	if (job.status === 'queued') {
		const ahead = job.ahead ?? 0
		return {
			title: t('pii_redaction', 'In the queue'),
			text: ahead === 0
				? t('pii_redaction', 'It is next.')
				: n('pii_redaction', '%n job is ahead.', '%n jobs are ahead.', ahead),
		}
	}
	if (COPYING.includes(job.status)) {
		return { title: t('pii_redaction', 'Creating the copy'), text: t('pii_redaction', 'The original stays unchanged.') }
	}
	switch (job.stage) {
	case 'fetching':
		return { title: t('pii_redaction', 'Loading the file'), text: t('pii_redaction', 'The file stays on this server.') }
	case 'checking':
		return { title: t('pii_redaction', 'Checking the file'), text: t('pii_redaction', 'A safety check runs before the analysis.') }
	case 'converting':
		return { title: t('pii_redaction', 'Converting to PDF'), text: t('pii_redaction', 'Large documents take a little longer.') }
	case 'rendering':
		return { title: t('pii_redaction', 'Creating the page image'), text: t('pii_redaction', 'Page 1 appears shortly.') }
	case 'indexing':
		return { title: t('pii_redaction', 'Reading the document'), text: t('pii_redaction', 'Text and positions are recorded, including content that is not visible.') }
	case 'reading_images':
		return { title: t('pii_redaction', 'Reading text in images'), text: t('pii_redaction', 'Pages with images take longer.') }
	default:
		return { title: t('pii_redaction', 'Analysis is starting'), text: t('pii_redaction', 'The job is being prepared.') }
	}
})

function failure(reason: string | null): [string, string] {
	switch (reason) {
	case 'render_failed':
		return [t('pii_redaction', 'The file could not be displayed'), t('pii_redaction', 'It may be damaged. Save it as PDF and analyse that.')]
	// Plan 03-08: the index child failed after the start; the remedy is the
	// sentence of the general failure (03-TEXTS.md Gruppe 5).
	case 'index_failed':
		return [t('pii_redaction', 'The document could not be read completely'), t('pii_redaction', 'Analyse the file again. If it persists, tell your administrators.')]
	case 'render_timeout':
		return [t('pii_redaction', 'The document is too complex to convert'), t('pii_redaction', 'Save it as PDF, upload it and check again.')]
	// L-02-09: an offered protection layer could not be loaded in the child (exit 71),
	// fail closed until the backend restarts. The text names no layer and no exit
	// code (T-02-74); the technical word stands in the admin notice only.
	case 'protection_broken':
		return [t('pii_redaction', 'The analysis is not possible right now'), t('pii_redaction', 'A protection for the analysis could not be started. Tell your administrators and analyse the file again afterwards.')]
	case 'out_of_memory':
		return [t('pii_redaction', 'Not enough memory'), t('pii_redaction', 'The analysis was stopped. Start it again later.')]
	case 'repeatedly_stuck':
		return [t('pii_redaction', 'The analysis got stuck'), t('pii_redaction', 'Stopped after three attempts. Tell your administrators.')]
	case 'backend_state_lost':
		return [t('pii_redaction', 'Intermediate data missing'), t('pii_redaction', 'The backend was reset. Analyse the file again.')]
	case 'target_not_writable':
		return [t('pii_redaction', 'Copy not created'), t('pii_redaction', 'The folder of the original is not writable. Analyse again afterwards.')]
	// 04-44: the copy found no room, or nobody may read the original any more.
	case 'storage_full':
		return [t('pii_redaction', 'Copy not created'), t('pii_redaction', 'There is not enough storage space. Free some up, then analyse the file again.')]
	case 'not_readable':
		return [t('pii_redaction', 'The original cannot be read'), t('pii_redaction', 'You have no access to it any more, or its storage is not available. Analyse it again once it can be opened.')]
	case 'unsupported_format':
		return [t('pii_redaction', 'Format not supported'), t('pii_redaction', 'Only PDF, DOCX and ODT can be analysed.')]
	case 'e2e_encrypted':
		return [t('pii_redaction', 'The file is end-to-end encrypted'), t('pii_redaction', 'The server cannot read it. If it may be stored unencrypted, analyse a copy from a normal folder.')]
	case 'encrypted_pdf':
		return [t('pii_redaction', 'The PDF is password-protected'), t('pii_redaction', 'Remove the password and analyse the file again.')]
	case 'encrypted_document':
		return [t('pii_redaction', 'The document is password-protected'), t('pii_redaction', 'Save it without a password and analyse the file again.')]
	case 'wrong_type':
		return [t('pii_redaction', 'The content does not match the file type'), t('pii_redaction', 'Save the file again as PDF, DOCX or ODT and analyse that.')]
	case 'damaged':
		return [t('pii_redaction', 'The file is damaged'), t('pii_redaction', 'Open it in the original program, save it again and analyse that.')]
	case 'too_large':
		return [t('pii_redaction', 'The file is too large to analyse'), t('pii_redaction', 'It exceeds a safety limit. Split it into smaller files or reduce the images.')]
	case 'too_many_pages':
		return [t('pii_redaction', 'The document has more than 300 pages'), t('pii_redaction', 'Split it into parts of at most 300 pages and analyse each part.')]
	case 'unsafe_content':
		return [t('pii_redaction', 'The file contains unsafe parts'), t('pii_redaction', 'It was not analysed, for protection. Save it as PDF in the original program and analyse that.')]
	case 'signature_declined':
		return [t('pii_redaction', 'Analysis cancelled'), t('pii_redaction', 'The signed PDF was not analysed. To redact it, analyse it again and confirm the notice.')]
	// L-02-02: the host lacks seccomp or Landlock, so DOCX and ODT are refused
	// before the download. The text names no abbreviation and no host state
	// (T-02-71); seccomp and Landlock stand in the admin notice only.
	case 'protection_missing':
		return [t('pii_redaction', 'Word and ODT files cannot be analysed on this server'), t('pii_redaction', 'A protection for the conversion is missing. Save the document as PDF and analyse that file, or tell your administrators.')]
	default:
		return [t('pii_redaction', 'The analysis failed'), t('pii_redaction', 'Analyse the file again. If it persists, tell your administrators.')]
	}
}

/** The status card of every state without a status line, or null. */
const card = computed<Card | null>(() => {
	const showFile = { href: fileLink.value, label: t('pii_redaction', 'Show in Files') }
	const goFiles = { href: filesLink.value, label: t('pii_redaction', 'Go to Files') }
	if (unavailable.value) {
		return { type: 'error', title: t('pii_redaction', 'This review is not available'), text: t('pii_redaction', 'It has ended or permission is missing. Analyse the file again.'), link: goFiles }
	}
	if (blocked.value) {
		return { type: 'info', title: t('pii_redaction', 'Review blocked for this share'), text: t('pii_redaction', 'The share no longer allows downloads. The person who shared it can allow them.'), link: null }
	}
	switch (job.status) {
	case 'published':
		return {
			type: 'success',
			title: t('pii_redaction', 'Copy created'),
			text: job.outputName === null ? '' : t('pii_redaction', '"%s" is next to the original.').replace('%s', job.outputName),
			link: job.outputFileId === null ? null : { href: generateUrl('/f/{fileId}', { fileId: job.outputFileId }), label: t('pii_redaction', 'Show copy in Files') },
		}
	case 'stale':
		return { type: 'warning', title: t('pii_redaction', 'The file has changed'), text: t('pii_redaction', 'The analysis was for the old version. Analyse the file again.'), link: showFile }
	case 'confirm':
		return { type: 'warning', title: t('pii_redaction', 'The PDF is signed'), text: t('pii_redaction', 'The signature is lost when redacting. The original stays signed. Continue?'), link: null }
	case 'cancelled': {
		// A declined signature notice ends the job too, but the file is still
		// there: its own text, not "The file was deleted" (02-TEXTS.md).
		if (job.reason === 'signature_declined') {
			const [title, sentence] = failure(job.reason)
			return { type: 'info', title, text: sentence, link: showFile }
		}
		return { type: 'info', title: t('pii_redaction', 'The file was deleted'), text: t('pii_redaction', 'The analysis was stopped.'), link: goFiles }
	}
	case 'expired':
		return { type: 'info', title: t('pii_redaction', 'This review has expired'), text: t('pii_redaction', 'Analyse the file again.'), link: null }
	case 'failed': {
		const [title, sentence] = failure(job.reason)
		// The user cannot open that file, the server names none either.
		return { type: 'error', title, text: sentence, link: job.reason === 'not_readable' ? goFiles : showFile }
	}
	default:
		return null
	}
})

const progress = computed(() => {
	// indexing has no counter (03-TEXTS.md Gruppe 4).
	if (job.stage === 'indexing') {
		return null
	}
	const total = job.pagesTotal
	if (total === null || total <= 0) {
		return null
	}
	return Math.round(100 * Math.min(job.pagesDone ?? 0, total) / total)
})
const counterText = computed(() => (job.stage === 'reading_images'
	// The backend counts pages with images here, not document pages (plan 03-13).
	? t('pii_redaction', '%1$s of %2$s pages with images')
	: t('pii_redaction', '%1$s of %2$s pages'))
	.replace('%1$s', String(job.pagesDone ?? 0))
	.replace('%2$s', String(job.pagesTotal ?? 0)))
const pageLabel = computed(() => job.pagesTotal !== null && job.pagesTotal > 0
	? t('pii_redaction', 'Page %1$s of %2$s').replace('%1$s', String(shownPage.value)).replace('%2$s', String(job.pagesTotal))
	: t('pii_redaction', 'Page %s').replace('%s', String(shownPage.value)))

const imageSrc = computed(() => {
	const base = generateUrl('/apps/pii_redaction/review/{jobId}/page/{n}', { jobId, n: shownPage.value })
	return imageRetry.value > 0 ? `${base}?r=${imageRetry.value}` : base
})
const frameStyle = computed(() => {
	const size = shownPage.value === 1 && imageWidth !== undefined && imageHeight !== undefined
		? { width: imageWidth, height: imageHeight }
		: naturalSize[shownPage.value]
	return size !== undefined && size.height > 0 ? { aspectRatio: `${size.width} / ${size.height}` } : {}
})
/**
 * The smallest width of a hint rectangle that the mark can still draw to
 * scale, in units of RECT_SCALE (Owner 17.12.2026, "ganze Zeile markieren").
 *
 * The mark has a min-width of 4 px (php/css/review.css). The narrowest page
 * image of the acceptance grid is the 375 px project: measured on 17.12.2026
 * at the local instance, the image is 343 px wide there, so 4 px are 1,17
 * Prozent of the page. A rectangle narrower than that is never drawn to its
 * own width at any width of the grid, it is always the bare minimum bar at
 * the left edge of the sheet.
 *
 * The threshold is set just above that limit, at 1,50 Prozent. Measured on
 * job 5 (pdf_hints_mixed.pdf) and job 2 of the same instance, the hint
 * rectangles are: offpage_text 0 (x0 = x1 = 0, degenerate), hidden_layer
 * 7264, invisible_text 7555, image_text_ocr 8181. The threshold therefore
 * lies 48 times below the narrowest real rectangle and above every
 * degenerate one, so no rectangle with a width of its own changes.
 */
const MIN_MARK_WIDTH = 150

/** The marked area over the image, in percent of the shown page. */
const markStyle = computed(() => {
	const rect = mark.value
	if (rect === null) {
		return null
	}
	const [x0, y0, x1, y1] = rect
	const share = (value: number): string => `${(100 * value / RECT_SCALE).toFixed(2)}%`
	// A rectangle without a width of its own marks the whole line at its
	// height. The height stays as it is: the mark says where the hint sits,
	// it never claims an area the rectangle does not carry.
	if (x1 - x0 < MIN_MARK_WIDTH) {
		return { left: '0%', top: share(y0), width: '100%', height: share(y1 - y0) }
	}
	return { left: share(x0), top: share(y0), width: share(x1 - x0), height: share(y1 - y0) }
})

function hintPlace(hint: Hint): string {
	return hint.page === null
		? t('pii_redaction', 'No page position')
		: t('pii_redaction', 'Page %s').replace('%s', String(hint.page))
}

/**
 * Only a hint with an area on a page of the document has a jump. Office
 * hints without a page position have none (Owner F3, 03-TEXTS.md).
 */
function canJump(hint: Hint): boolean {
	return hint.page !== null && hint.rect !== null
		&& (job.pagesTotal === null || hint.page <= job.pagesTotal)
}

// -- polling ----------------------------------------------------------------

function apply(data: Record<string, unknown>): void {
	job.status = text(data.status) ?? job.status
	job.stage = text(data.stage)
	job.reason = text(data.reason)
	job.ahead = int(data.ahead)
	job.pagesDone = int(data.pagesDone)
	job.pagesTotal = int(data.pagesTotal)
	job.backendReady = data.backendReady === true
	job.outputFileId = int(data.outputFileId)
	job.outputName = text(data.outputName)
	job.macrosRemoved = data.macrosRemoved === true
	job.signatureConfirmed = data.signatureConfirmed === true
	job.ownerProtectionDropped = data.ownerProtectionDropped === true
	hints.value = parseHints(data.hints)
	hintsAcknowledged.value = data.hintsAcknowledged === true
	// The status route reports a download block added after the page loaded.
	if (data.recheck === 'download_blocked') {
		blocked.value = true
	}
}

/**
 * confirm and review wait for the user, nothing changes on the server. But a
 * failed look at the state is repeated in every state: the page says so.
 */
function changesOrRetry(): boolean {
	return pollFailed.value || (isOpen.value && job.status !== 'confirm')
}

function schedule(delay: number): void {
	if (timer !== null) {
		clearTimeout(timer)
	}
	timer = null
	if (stopped || !changesOrRetry() || document.visibilityState === 'hidden') {
		return
	}
	timer = setTimeout(() => {
		void poll()
	}, delay)
}

async function poll(): Promise<void> {
	if (stopped || jobId === 0) {
		return
	}
	const asked = changes
	try {
		const response = await axios.get(generateUrl('/apps/pii_redaction/api/v1/jobs/{jobId}', { jobId }))
		if (asked !== changes) {
			schedule(POLL_MS)
			return
		}
		apply((response.data ?? {}) as Record<string, unknown>)
		pollFailed.value = false
		failures = 0
		schedule(POLL_MS)
	} catch (error) {
		const status = (error as { response?: { status?: number } }).response?.status
		if (status === 404) {
			unavailable.value = true
			stopped = true
			return
		}
		if (status === 401) {
			sessionExpired.value = true
			stopped = true
			return
		}
		pollFailed.value = true
		schedule(BACKOFF_MS[Math.min(failures, BACKOFF_MS.length - 1)])
		failures += 1
	}
}

function onVisibility(): void {
	if (document.visibilityState === 'hidden') {
		if (timer !== null) {
			clearTimeout(timer)
			timer = null
		}
		return
	}
	if (changesOrRetry() && !stopped) {
		void poll()
	}
}

// -- actions ----------------------------------------------------------------

/**
 * A change by the user. What poll() asked before or during it answers with the
 * state from before, which would bring back a question already answered.
 */
async function change(url: string): Promise<{ data: unknown }> {
	changes += 1
	try {
		return await axios.post(url)
	} finally {
		changes += 1
	}
}

async function requestCopy(): Promise<void> {
	if (posting.value) {
		return
	}
	posting.value = true
	postFailed.value = false
	hintsRefused.value = false
	try {
		const response = await change(generateUrl('/apps/pii_redaction/review/{jobId}/placeholder', { jobId }))
		const status = text((response.data as Record<string, unknown> | null)?.status)
		job.status = status ?? 'approved'
		job.stage = 'waiting'
		await nextTick()
		stateRegion.value?.focus()
		schedule(POLL_MS)
	} catch (error) {
		const response = (error as { response?: { status?: number, data?: { reason?: unknown, hintsPending?: unknown } } }).response
		const data = response?.data
		const reason = data?.reason
		if (data?.hintsPending === true) {
			// The server holds the copy until the current hints are
			// acknowledged; the state is loaded again (T-03-22).
			hintsRefused.value = true
			hintsAcknowledged.value = false
			stopped = false
			void poll()
		} else if (reason === 'download_blocked') {
			blocked.value = true
		} else if (reason === 'original_changed' || (response?.status === 409 && reason === undefined)) {
			// Without a reason the job is no longer in review: another tab or
			// a change of the file was faster. A second try cannot help, the
			// page shows the state of now. backend_unavailable is a 409 too,
			// but the job still waits here and a second try can help.
			void poll()
		} else {
			postFailed.value = true
		}
	} finally {
		posting.value = false
	}
}

/**
 * The answer to the signature notice (D-02-04): confirm sends the job back
 * into the queue, decline ends it. Only the status word of the answer is
 * taken over; CSRF stays on through @nextcloud/axios.
 */
async function decide(answer: 'confirm' | 'decline'): Promise<void> {
	if (deciding.value !== null) {
		return
	}
	deciding.value = answer
	decideFailed.value = false
	try {
		const url = answer === 'confirm'
			? generateUrl('/apps/pii_redaction/review/{jobId}/confirm', { jobId })
			: generateUrl('/apps/pii_redaction/review/{jobId}/decline', { jobId })
		const response = await change(url)
		const status = text((response.data as Record<string, unknown> | null)?.status)
		job.status = status ?? (answer === 'confirm' ? 'queued' : 'cancelled')
		if (job.status === 'cancelled') {
			job.reason = 'signature_declined'
		}
		job.stage = null
		await nextTick()
		stateRegion.value?.focus()
		schedule(POLL_MS)
	} catch (error) {
		const response = (error as { response?: { status?: number, data?: { reason?: unknown, status?: unknown } } }).response
		if (response?.status === 404) {
			unavailable.value = true
			stopped = true
		} else if (response?.status === 401) {
			sessionExpired.value = true
			stopped = true
		} else if (response?.data?.reason === 'download_blocked') {
			blocked.value = true
		} else if (response?.data?.reason === 'original_changed' || response?.status === 409) {
			void poll()
		} else {
			decideFailed.value = true
		}
	} finally {
		deciding.value = null
	}
}

/**
 * The acknowledgment of the hints (D-03-01). Stored on the server first; the
 * box stays ticked and locked only after a stored answer.
 */
async function acknowledge(value: unknown): Promise<void> {
	if (value !== true || hintsAcknowledged.value || acknowledging.value) {
		return
	}
	acknowledging.value = true
	ackFailed.value = false
	try {
		await change(generateUrl('/apps/pii_redaction/review/{jobId}/hints/seen', { jobId }))
		hintsAcknowledged.value = true
		hintsRefused.value = false
	} catch (error) {
		const response = (error as { response?: { status?: number, data?: { reason?: unknown } } }).response
		if (response?.status === 404) {
			unavailable.value = true
			stopped = true
		} else if (response?.status === 401) {
			sessionExpired.value = true
			stopped = true
		} else if (response?.data?.reason === 'download_blocked') {
			blocked.value = true
		} else if (response?.status === 409) {
			// Another tab, a change of the file or the retention was faster.
			// Only the state of now tells whether a second try can help, so
			// nothing is said before it is here. The box stays locked so long.
			stopped = false
			await poll()
			if (!isReady.value) {
				// The box and its section are gone, the focus goes to the card.
				await nextTick()
				stateRegion.value?.focus()
			} else if (!hintsAcknowledged.value && !pollFailed.value && !sessionExpired.value) {
				ackFailed.value = true
			}
		} else {
			ackFailed.value = true
		}
	} finally {
		acknowledging.value = false
	}
}

function showPage(page: number, rect: Hint['rect']): void {
	if (page !== shownPage.value) {
		imageLoading.value = true
		imageFailed.value = false
		imageRetry.value = 0
	}
	shownPage.value = page
	mark.value = rect
}

/**
 * Brings the mark into the view of the scroller #pii-review. Without this the
 * focus of the caption alone scrolls the caption into view, and the mark above
 * it stays outside the view (measured at 1280 px: scrollTop at its maximum,
 * the mark not visible).
 */
function revealMark(): void {
	markRegion.value?.scrollIntoView({ block: 'center', inline: 'nearest' })
}

/** The jump to the location of a hint; the focus goes to the caption. */
async function jumpTo(index: number): Promise<void> {
	const hint = hints.value[index]
	if (hint === undefined || !canJump(hint)) {
		return
	}
	lastJump.value = index
	showPage(hint.page as number, hint.rect)
	await nextTick()
	// First the mark into view, then the focus without a scroll of its own.
	revealMark()
	captionRegion.value?.focus({ preventScroll: true })
}

/** Back to page 1; the focus returns to the entry of the last jump. */
async function backToFirst(): Promise<void> {
	showPage(1, null)
	const index = lastJump.value
	lastJump.value = null
	await nextTick()
	if (index !== null) {
		document.getElementById(`pii-hint-jump-${index}`)?.focus()
	}
}

async function onImageLoad(event: Event): Promise<void> {
	imageLoading.value = false
	const target = event.target as HTMLImageElement | null
	if (target !== null && target.naturalWidth > 0 && target.naturalHeight > 0) {
		naturalSize[shownPage.value] = { width: target.naturalWidth, height: target.naturalHeight }
	}
	// A jump to another page draws the mark only once this image is there.
	if (mark.value !== null) {
		await nextTick()
		revealMark()
	}
}

async function onImageError(): Promise<void> {
	imageLoading.value = false
	// A failed image can mean the file changed or the share closed: the
	// status decides, otherwise the warning card offers a new attempt.
	stopped = false
	await poll()
	if (job.status === 'review' && !unavailable.value) {
		imageFailed.value = true
	}
}

function retryImage(): void {
	imageFailed.value = false
	imageLoading.value = true
	imageRetry.value += 1
}

function reloadPage(): void {
	window.location.reload()
}

// -- title ------------------------------------------------------------------

const titleSuffix = (() => {
	const at = document.title.indexOf(' - ')
	return at >= 0 ? document.title.slice(at) : ''
})()

watch(heading, () => {
	const title = nameVisible.value
		? t('pii_redaction', 'Review: %s').replace('%s', startName as string)
		: t('pii_redaction', 'Review')
	document.title = title + titleSuffix
}, { immediate: true })

// Once open becomes closed (review, end states) the timer simply ends.
watch(isOpen, (open) => {
	if (open) {
		schedule(POLL_MS)
	}
})

onMounted(() => {
	document.addEventListener('visibilitychange', onVisibility)
	schedule(POLL_MS)
})

onBeforeUnmount(() => {
	stopped = true
	document.removeEventListener('visibilitychange', onVisibility)
	if (timer !== null) {
		clearTimeout(timer)
	}
})
</script>
