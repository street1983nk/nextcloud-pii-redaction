#!/usr/bin/env bash
# The hints of phase 3 end to end on the real instance (03-15-PLAN.md, DOC-01,
# DOC-03, DOC-04, D-03-01, D-03-03, T-03-39 to T-03-41, T-03-48), as alice:
#
# 1. Fixtures of ci/make_index_fixtures.py --no-images --mixed (the runner has
#    no Pillow): pdf_hints_mixed.pdf (text left of the page, render mode 3, a
#    layer that is off, an Info author), pdf_ocr_bitmap.pdf (the marker only
#    as pixels of the stroke font) and docx_hints_mixed.docx (w:vanish and a
#    comment), uploaded under fixed ASCII names without the canary.
# 2. Three analyses, each until review.
# 3. The rows of oc_pii_job_hints of each job: every hint_type is a word of
#    HintType.php of the installed app, every other column a number or NULL,
#    and the expected words are there (offpage_text, invisible_text,
#    hidden_layer, document_properties; image_text_ocr, owner answer F2;
#    hidden_text, comments).
# 5. The lock (D-03-01): POST placeholder as alice answers 409 with
#    hintsPending true, hints/seen as bob 404, hints/seen as alice 200,
#    placeholder again 202; the job runs to the copy.
# 4. Positive control while the jobs are in review, before any copy: the
#    UTF-32LE search finds the canary in work/<job>/index of each job. For the bitmap job this is
#    also the proof that the OCR ran in the real setup, the canary stands
#    there only as pixels. The UTF-8 search finds it neither in hints.json
#    nor in the index folder (header, candidates.json).
# 6. After published and purge: work/<job> of the three jobs is gone and both
#    searches find the canary nowhere in the volume, except in work/<id> of a
#    job that is still held (open status or purge pending, D-03-03: the index
#    lives until purge). Then ci/out/hints-ok, which ci/canary.sh asks for.
#
# The volume search runs grep in the backend container (Debian grep, no
# Python needed). Output: numbers, words of closed lists, ids and file paths
# of the volume, never a line of a file and never the canary.
#
# ci/canary.sh loads the search functions with HINTS_SOURCE_ONLY=1, so both
# scripts search the same way (the caller sets CANARY).
#
# Uses the contract of ci/lib.sh plus BACKEND_CONTAINER and DB_KIND (and
# DB_CONTAINER, DB_USER, DB_PASS, DB_NAME on the MariaDB leg).
set -euo pipefail

# -- the volume search ---------------------------------------------------------------

# canary_utf32le <text>: a grep -P pattern of the text as UTF-32LE code units,
# one \xNN\x00\x00\x00 per character (capitals and digits only).
canary_utf32le() {
	local chars="$1" pattern="" index
	if ! [[ "${chars}" =~ ^[A-Z0-9]+$ ]]; then
		echo "FAIL: the canary is not made of capitals and digits" >&2
		return 2
	fi
	for ((index = 0; index < ${#chars}; index++)); do
		pattern+=$(printf '\\x%02x\\x00\\x00\\x00' "'${chars:index:1}")
	done
	printf '%s' "${pattern}"
}

# canary_hit_files <utf8|utf32le> <root> [command prefix...]: the files under
# root that hold the canary in that encoding, one path per line. grep runs
# behind the prefix (docker exec <container>) and prints counts only (-c);
# exit 1 of grep is "no hit", every other exit an error.
canary_hit_files() {
	local encoding="$1" root="$2" counts status=0 pattern
	shift 2
	: "${CANARY:?CANARY is not set}"
	case "${encoding}" in
		utf8)
			counts=$("$@" env LC_ALL=C grep -r -c -a -F -H -- "${CANARY}" "${root}") || status=$?
			;;
		utf32le)
			pattern=$(canary_utf32le "${CANARY}") || return 2
			counts=$("$@" env LC_ALL=C grep -r -c -a -P -H -- "${pattern}" "${root}") || status=$?
			;;
		*)
			echo "FAIL: unknown encoding ${encoding}" >&2
			return 2
			;;
	esac
	if [ "${status}" -gt 1 ]; then
		echo "FAIL: grep could not search ${root} (exit ${status})" >&2
		return 2
	fi
	if [ -n "${counts}" ]; then
		printf '%s\n' "${counts}" | awk '{ n = $0; sub(/^.*:/, "", n); p = $0; sub(/:[0-9]+$/, "", p); if (n + 0 > 0) print p }'
	fi
}

# canary_hits <utf8|utf32le> <root> [command prefix...]: the number of files
# under root that hold the canary in that encoding.
canary_hits() {
	local files
	files=$(canary_hit_files "$@") || return 2
	if [ -z "${files}" ]; then
		echo 0
	else
		printf '%s\n' "${files}" | wc -l | tr -d ' '
	fi
}

# canary_outside <root> <held job ids, space separated> [command prefix...]:
# the number of files under root that hold the canary in either encoding and
# lie outside root/work/<id>/ of every held job. The file paths go to stderr
# (paths of the volume, no content).
canary_outside() {
	local root="$1" held="$2" files wide
	shift 2
	files=$(canary_hit_files utf8 "${root}" "$@") || return 2
	wide=$(canary_hit_files utf32le "${root}" "$@") || return 2
	printf '%s\n%s\n' "${files}" "${wide}" | awk -v root="${root%/}" -v held="${held}" '
		BEGIN { split(held, ids, " "); for (i in ids) keep[root "/work/" ids[i] "/"] = 1 }
		NF == 0 { next }
		{
			inside = 0
			for (prefix in keep) if (index($0, prefix) == 1) inside = 1
			if (!inside && !($0 in seen)) { seen[$0] = 1; n++; print "outside a held job: " $0 | "cat >&2" }
		}
		END { print n + 0 }'
}

if [ "${HINTS_SOURCE_ONLY:-}" = "1" ]; then
	return 0
fi

# shellcheck source=ci/lib.sh
. "$(dirname "$0")/lib.sh"

: "${BACKEND_CONTAINER:?BACKEND_CONTAINER is required}"
FIXTURES="${CI_OUT}/index-fixtures"
FOLDER='hinweise'
HINT_TYPES_FILE="${NC_ROOT}/apps/pii_redaction/lib/Model/HintType.php"
MARKER="${CI_OUT}/hints-ok"
rm -f "${MARKER}"
BACKEND=(docker exec "${BACKEND_CONTAINER}")

# -- 1. fixtures and upload -------------------------------------------------------------

python3 "${CI_DIR}/make_index_fixtures.py" --no-images --mixed "${FIXTURES}" > "${CI_OUT}/index-fixtures.txt"
for name in pdf_hints_mixed.pdf pdf_ocr_bitmap.pdf docx_hints_mixed.docx; do
	[ -s "${FIXTURES}/${name}" ] || fail "the fixture ${name} was not written"
done

[ -s "${HINT_TYPES_FILE}" ] || fail "HintType.php of the installed app is missing"
mapfile -t WORDS < <(sed -n "s/^[[:space:]]*case [A-Za-z]* = '\([a-z_]*\)';$/\1/p" "${HINT_TYPES_FILE}")
[ "${#WORDS[@]}" -ge 20 ] || fail "only ${#WORDS[@]} hint words read from HintType.php"
echo "hint words of the installed app: ${#WORDS[@]}"

curl -sfS -u "alice:$(password_of alice)" -X MKCOL "$(dav_url alice "${FOLDER}")" > /dev/null \
	|| fail "the folder ${FOLDER} could not be created"
declare -A SOURCE=(
	[hints-mixed.pdf]=pdf_hints_mixed.pdf
	[hints-bitmap.pdf]=pdf_ocr_bitmap.pdf
	[hints-office.docx]=docx_hints_mixed.docx
)
declare -A EXPECTED=(
	[hints-mixed.pdf]='offpage_text invisible_text hidden_layer document_properties'
	[hints-bitmap.pdf]='image_text_ocr'
	[hints-office.docx]='hidden_text comments'
)
NAMES=(hints-mixed.pdf hints-bitmap.pdf hints-office.docx)
declare -A JOB=()

for name in "${NAMES[@]}"; do
	curl -sfS -u "alice:$(password_of alice)" -T "${FIXTURES}/${SOURCE[${name}]}" \
		"$(dav_url alice "${FOLDER}/${name}")" > /dev/null || fail "upload of ${name} failed"
	id=$(fileid_of alice "${FOLDER}/${name}")
	[[ "${id}" =~ ^[0-9]+$ ]] || fail "no file id for ${name}"
	job=$(start_job alice "${id}" 201)
	[[ "${job}" =~ ^[0-9]+$ ]] || fail "the start of ${name} gave no job id"
	JOB[${name}]="${job}"
	echo "${name}: job ${job} started"
done

# -- 2. until review --------------------------------------------------------------------

for name in "${NAMES[@]}"; do
	PROGRESS_LOG="${CI_OUT}/progress-hints-${JOB[${name}]}.log"
	export PROGRESS_LOG
	: > "${PROGRESS_LOG}"
	wait_status alice "${JOB[${name}]}" review
	echo "${name}: job ${JOB[${name}]} in review"
done
unset PROGRESS_LOG

# -- 3. the hint rows -------------------------------------------------------------------

db_init
for name in "${NAMES[@]}"; do
	job="${JOB[${name}]}"
	rows=$(db_query "SELECT * FROM oc_pii_job_hints WHERE job_id = ${job}")
	[ -n "${rows}" ] || fail "${name}: no row in oc_pii_job_hints for job ${job}"
	# Exactly one column per row is no number (or NULL): the word.
	found=$(printf '%s\n' "${rows}" | awk -F '\t' '
		{
			words = 0
			for (i = 1; i <= NF; i++) if ($i !~ /^-?[0-9]*$/) { words++; word = $i }
			if (words != 1) { print "BAD"; exit }
			print word
		}')
	if printf '%s\n' "${found}" | grep -qx 'BAD'; then
		fail "${name}: a row of oc_pii_job_hints has not exactly one word beside numbers"
	fi
	while read -r word; do
		known=no
		for allowed in "${WORDS[@]}"; do
			[ "${word}" = "${allowed}" ] && known=yes
		done
		[ "${known}" = "yes" ] || fail "${name}: hint_type '${word:0:32}' is no word of HintType.php"
	done <<< "${found}"
	for word in ${EXPECTED[${name}]}; do
		printf '%s\n' "${found}" | grep -qx "${word}" || fail "${name}: the hint ${word} is missing"
	done
	echo "${name}: $(printf '%s\n' "${rows}" | wc -l | tr -d ' ') hint rows, words $(printf '%s\n' "${found}" | sort -u | tr '\n' ' ')"
done

# -- 4. positive control in review (before any copy) --------------------------------------

ROOT=$("${BACKEND[@]}" printenv APP_PERSISTENT_STORAGE)
[ -n "${ROOT}" ] || fail "the container names no APP_PERSISTENT_STORAGE"
for name in "${NAMES[@]}"; do
	work="${ROOT}/work/${JOB[${name}]}"
	hits=$(canary_hits utf32le "${work}/index" "${BACKEND[@]}") # positive control
	[ "${hits}" -ge 1 ] || fail "positive control failed: the UTF-32LE search finds the canary in no file of the index of ${name}"
	hits_json=$(canary_hits utf8 "${work}/hints.json" "${BACKEND[@]}")
	[ "${hits_json}" = "0" ] || fail "hints.json of ${name} carries the canary"
	hits_index=$(canary_hits utf8 "${work}/index" "${BACKEND[@]}")
	[ "${hits_index}" = "0" ] || fail "the index folder of ${name} carries the canary as UTF-8"
	echo "${name}: positive control, UTF-32LE in ${hits} index files, UTF-8 in hints.json 0, in the index folder 0"
done
echo "positive control: the OCR of the real setup read the block letters of hints-bitmap.pdf into the index"

# -- 5. the lock and the copy -----------------------------------------------------------------

for name in "${NAMES[@]}"; do
	job="${JOB[${name}]}"
	body="${CI_OUT}/hints-${job}.json"
	code=$(req alice POST "${APP_PATH}/review/${job}/placeholder" "${body}" "${body}.headers")
	[ "${code}" = "409" ] || fail "${name}: placeholder before the acknowledgment answered ${code}, expected 409"
	[ "$(json_field "${body}" hintsPending)" = "True" ] || fail "${name}: the 409 does not say hintsPending true"
	code=$(req bob POST "${APP_PATH}/review/${job}/hints/seen" "${body}" "${body}.headers")
	[ "${code}" = "404" ] || fail "${name}: hints/seen as bob answered ${code}, expected 404"
	code=$(req alice POST "${APP_PATH}/review/${job}/hints/seen" "${body}" "${body}.headers")
	[ "${code}" = "200" ] || fail "${name}: hints/seen as alice answered ${code}, expected 200"
	[ "$(json_field "${body}" hintsAcknowledged)" = "True" ] || fail "${name}: hints/seen did not acknowledge"
	code=$(req alice POST "${APP_PATH}/review/${job}/placeholder" "${body}" "${body}.headers")
	[ "${code}" = "202" ] || fail "${name}: placeholder after the acknowledgment answered ${code}, expected 202"
	echo "${name}: 409 hintsPending, bob 404, alice 200, then 202"

	wait_status alice "${job}" verified published
	status=""
	for round in $(seq 1 30); do
		cron_round
		job_status alice "${job}" "${CI_OUT}/status-${job}.json" > /dev/null
		status=$(json_field "${CI_OUT}/status-${job}.json" status)
		[ "${status}" = "published" ] && break
		case "${status}" in failed | stale | cancelled | expired) fail "${name}: job ${job} ended as ${status}" ;; esac
		sleep 2
	done
	[ "${status}" = "published" ] || fail "${name}: job ${job} is ${status} after ${round} cron rounds"
	output=$(json_field "${CI_OUT}/status-${job}.json" outputName)
	curl -sfS -u "alice:$(password_of alice)" -o "${CI_OUT}/copy-${job}.pdf" "$(dav_url alice "${FOLDER}/${output}")" \
		|| fail "${name}: the copy could not be downloaded"
	python3 "${CI_DIR}/pdf_text.py" "${CI_OUT}/copy-${job}.pdf" > "${CI_OUT}/copy-${job}.txt"
	grep -qF 'Placeholder from PII Redaction' "${CI_OUT}/copy-${job}.txt" \
		|| fail "${name}: the copy is not the placeholder (positive control of the reader)"
	if grep -qF "${CANARY}" "${CI_OUT}/copy-${job}.txt" || grep -aqF "${CANARY}" "${CI_OUT}/copy-${job}.pdf"; then
		fail "${name}: the copy carries the canary"
	fi
	echo "${name}: job ${job} published"
done

# -- 6. after purge ----------------------------------------------------------------------------

for name in "${NAMES[@]}"; do
	job="${JOB[${name}]}"
	task="purge"
	for _ in $(seq 1 60); do
		task=$(db_query "SELECT COALESCE(task, '') FROM oc_pii_jobs WHERE id = ${job}")
		[ -z "${task}" ] && break
		sleep 2
	done
	[ -z "${task}" ] || fail "${name}: job ${job} still has the task '${task}' after 120 s"
	if "${BACKEND[@]}" test -e "${ROOT}/work/${job}"; then
		fail "${name}: work/${job} is still in the volume after purge"
	fi
done

open_statuses="'queued','analyzing','confirm','review','approved','applying','verified'"
held=$(db_query "SELECT id FROM oc_pii_jobs WHERE status IN (${open_statuses}) OR task = 'purge'" | tr '\n' ' ')
for name in "${NAMES[@]}"; do
	case " ${held} " in *" ${JOB[${name}]} "*) fail "${name}: job ${JOB[${name}]} is still held" ;; esac
done
outside=$(canary_outside "${ROOT}" "${held}" "${BACKEND[@]}")
[ "${outside}" = "0" ] || fail "after purge the canary stands in ${outside} files of the volume outside a held job"
echo "after purge: work/<job> of the three jobs gone, the canary in no file outside the $(wc -w <<< "${held}" | tr -d ' ') held jobs (UTF-8 and UTF-32LE)"

printf 'jobs %s %s %s\n' "${JOB[hints-mixed.pdf]}" "${JOB[hints-bitmap.pdf]}" "${JOB[hints-office.docx]}" > "${MARKER}"
echo "hints done"
