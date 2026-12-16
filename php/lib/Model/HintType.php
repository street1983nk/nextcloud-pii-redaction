<?php

declare(strict_types=1);

namespace OCA\PiiRedaction\Model;

/**
 * The closed list of hint words (phase 3, DOC-03, D-03-01): what the reviewer
 * is told about content the page does not show. The container holds the same
 * words in backend/src/pii_redaction_backend/index/model.py (HintType), in
 * the same order; backend/tests/test_php_schema.py holds both sides together.
 *
 * Stored in pii_job_hints.hint_type (32 characters). A hint carries this word
 * and numbers only, never a text of the document: QueueController::ackReview
 * refuses any other word with a 400.
 */
enum HintType: string {
	case OffpageText = 'offpage_text';
	case InvisibleText = 'invisible_text';
	case TransparentText = 'transparent_text';
	case WhiteText = 'white_text';
	case CoveredText = 'covered_text';
	case TinyText = 'tiny_text';
	case HiddenLayer = 'hidden_layer';
	case ActualtextDiffers = 'actualtext_differs';
	case AnnotationText = 'annotation_text';
	case FormField = 'form_field';
	case Attachment = 'attachment';
	case OlderRevision = 'older_revision';
	case Bookmarks = 'bookmarks';
	case DocumentProperties = 'document_properties';
	case XmpMetadata = 'xmp_metadata';
	case HiddenText = 'hidden_text';
	case UnusedHeaderFooter = 'unused_header_footer';
	case Comments = 'comments';
	case TrackedChanges = 'tracked_changes';
	case EmbeddedObject = 'embedded_object';
	case AltText = 'alt_text';
	case FieldCode = 'field_code';
	case HiddenPart = 'hidden_part';
	case ImageTextOcr = 'image_text_ocr';
	case ImageTextUnread = 'image_text_unread';
	case OcrLowResolution = 'ocr_low_resolution';
}
