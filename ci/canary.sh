#!/usr/bin/env bash
# The canary and the test file names in no database, log or copy
# (01-17-PLAN.md, success criterion 5, decision 10, pitfall I). Runs last.
#
# 1. Positive control first: the canary PIIKANARIE7Q4XZ9 stands in the
#    uploaded originals of alice (grep -aF on the PDF, unzip -p of
#    word/document.xml and content.xml). Without it every search below would
#    be worthless, so a miss stops with "positive control failed".
# 2. Dumps into ci/out/ (named *-dump.* or *.sql, never uploaded, T-01-17-06):
#    the whole Nextcloud database (SQLite iterdump through python3, MariaDB a
#    complete mariadb-dump: the canary may stand in no table), the rows of the
#    oc_pii_* tables, the container log, the HaRP log, state.db of the
#    container, the text of every copy (ci/pdf_text.py).
# 3. grep -F of the canary (and of its hex form, the way SQLite dumps a BLOB)
#    in all of them, in data/nextcloud.log, in the PHP server log and in the
#    status answers and logs of ci/out that are uploaded: no hit anywhere.
# 4. The test file names (Bescheid 2026-114, Antrag, Vermerk) in no line of
#    the container log, the HaRP log, the PHP server log, data/nextcloud.log,
#    the oc_pii_* rows and state.db. Positive control: the full database dump
#    carries all three (oc_filecache), so the search does find them.
#
# 5. nextcloud.log runs at loglevel 1 (info) in CI only (owner 14.11.2026,
#    set by deploy-harp.yml, never by the app): positive control that the log
#    does carry info lines of this app ("PII Redaction: ..." at level 1, e.g.
#    the refused starts of ci/rights.sh), so the scans of 3. and 4. see the
#    info lines of the app and not only its warnings. Not debug: that level
#    brings core lines with paths.
#
# 6. The volume of the container after the last purge (plan 03-15): the
#    search of ci/hints.sh in UTF-8 and UTF-32LE over the whole volume finds
#    the canary in no file outside work/<id>/ of a job that is still held
#    (open status or purge pending). It needs ci/out/hints-ok, the marker of
#    ci/hints.sh: without that run the search had no positive control in this
#    run. oc_pii_job_hints is part of the oc_pii_* rows of 2. and 3.; a check
#    by name keeps it there.
#
# Not scanned, by name: the page images (PNG, pixels and no text) and
# work/<job>/src in the volume of the container (the downloaded original
# itself, purged with the job) and work/<job>/index (the position index,
# code points as UTF-32LE, lives only until purge, D-03-03; ci/hints.sh
# proves a hit before and none after), both only while the job is held. Two
# request lines are taken out of the name search, never out of the canary
# search: in the PHP server log the access line of a WebDAV request (its
# path is the one the test client chose), and
# in data/nextcloud.log the "url" field of an entry made during such a
# request. Since loglevel 1 a 404 of such a request also leaves the core
# exception Sabre NotFound "File with name P could not be located" in both
# logs (ci/seed.sh asks for the file behind the ACL as carol on purpose):
# that line goes too, but only when it belongs to a WebDAV 404 on exactly P
# (ci/names_filter.py). The numbers of lines taken out are printed.
#
# Uses the contract of ci/lib.sh plus DB_KIND, BACKEND_CONTAINER,
# HARP_CONTAINER and PHP_SERVER_LOG (default ${RUNNER_TEMP}/php-server.log).
#
# The step-log mode (plan 04-30, T-04-85): ci/canary.sh --step-logs LOGDIR CONTROL...
# sandbox.yml and python.yml build and check the leak zoo, whose every marker
# carries the canary, and tee what those steps print into LOGDIR under
# RUNNER_TEMP. No Nextcloud stands in those jobs, so this mode runs before
# ci/lib.sh is sourced and needs none of its contract; it reads the canary out
# of the line CANARY='...' of ci/lib.sh, the one source, without sourcing it.
# Positive control first: the canary stands in every CONTROL (a file, or a
# folder searched recursively). Then every file below LOGDIR is searched for
# the canary and its hex form; an empty or missing LOGDIR is a failure, a
# search over nothing proves nothing. Only counts and file names are printed,
# never a line that matched. The files of LOGDIR hold the output without the
# masking of GitHub, so no step uploads them (tests/test_workflows.py).
set -euo pipefail

if [ "${1:-}" = "--step-logs" ]; then
	shift
	if [ "$#" -lt 2 ]; then
		echo "FAIL: usage: ci/canary.sh --step-logs LOGDIR CONTROL..." >&2
		exit 1
	fi
	logdir="$1"
	shift
	step_canary=$(sed -n "s/^CANARY='\([A-Za-z0-9]*\)'\$/\1/p" "$(dirname "$0")/lib.sh")
	if [ -z "${step_canary}" ] || [ "$(printf '%s\n' "${step_canary}" | wc -l)" -ne 1 ]; then
		echo "FAIL: ci/lib.sh names no single canary" >&2
		exit 1
	fi
	step_hex=$(printf '%s' "${step_canary}" | od -An -tx1 | tr -d ' \n')
	for control in "$@"; do
		if [ -d "${control}" ]; then
			grep -raqF -e "${step_canary}" "${control}" \
				|| { echo "FAIL: positive control failed: the canary is in no file below ${control}" >&2; exit 1; }
		elif [ -f "${control}" ]; then
			grep -aqF -e "${step_canary}" "${control}" \
				|| { echo "FAIL: positive control failed: the canary is not in ${control}" >&2; exit 1; }
		else
			echo "FAIL: positive control failed: ${control} does not exist" >&2
			exit 1
		fi
	done
	echo "positive control: the canary stands in all $# controls"
	if [ ! -d "${logdir}" ]; then
		echo "FAIL: the step log folder ${logdir} is missing" >&2
		exit 1
	fi
	shopt -s globstar nullglob dotglob
	logs=()
	for path in "${logdir}"/**; do
		if [ -f "${path}" ]; then
			logs+=("${path}")
		fi
	done
	shopt -u globstar nullglob dotglob
	if [ "${#logs[@]}" -eq 0 ]; then
		echo "FAIL: the step log folder ${logdir} holds no file; a search over nothing proves nothing" >&2
		exit 1
	fi
	step_hits=0
	for path in "${logs[@]}"; do
		if grep -aqF -e "${step_canary}" "${path}" || grep -aqiF -e "${step_hex}" "${path}"; then
			echo "FAIL: the canary stands in ${path}" >&2
			step_hits=$((step_hits + 1))
		fi
	done
	echo "step logs: controls=$# files=${#logs[@]} hits=${step_hits}"
	[ "${step_hits}" -eq 0 ] || exit 1
	exit 0
fi

# shellcheck source=ci/lib.sh
. "$(dirname "$0")/lib.sh"

: "${BACKEND_CONTAINER:?BACKEND_CONTAINER is required}"
: "${HARP_CONTAINER:?HARP_CONTAINER is required}"
PHP_SERVER_LOG="${PHP_SERVER_LOG:-${RUNNER_TEMP:-/tmp}/php-server.log}"
# Six runs of ci/flow.sh with two copies each, three of ci/hints.sh (03-15).
EXPECTED_COPIES="${EXPECTED_COPIES:-15}"
[ "${CANARY}" = 'PIIKANARIE7Q4XZ9' ] || fail "ci/lib.sh carries another canary"
CANARY_HEX=$(printf '%s' "${CANARY}" | od -An -tx1 | tr -d ' \n')
NAMES=('Bescheid 2026-114' 'Bescheid%202026-114' 'Antrag' 'Vermerk')

db_init
DATA_DIR=$(occ config:system:get datadirectory)
[ -d "${DATA_DIR}/alice/files" ] || fail "the data directory of alice is missing"

# -- 1. positive control -----------------------------------------------------------

grep -aqF "${CANARY}" "${DATA_DIR}/alice/files/Bescheid 2026-114.pdf" \
	|| fail "positive control failed: the canary is not in the PDF of alice"
unzip -p "${DATA_DIR}/alice/files/Antrag.docx" word/document.xml | grep -aF "${CANARY}" > /dev/null \
	|| fail "positive control failed: the canary is not in word/document.xml of the DOCX"
unzip -p "${DATA_DIR}/alice/files/Vermerk.odt" content.xml | grep -aF "${CANARY}" > /dev/null \
	|| fail "positive control failed: the canary is not in content.xml of the ODT"
echo "positive control: the canary stands in the PDF, the DOCX and the ODT of alice"

# -- 2. the dumps --------------------------------------------------------------------

DB_DUMP="${CI_OUT}/nextcloud-db-dump.sql"
PII_DUMP="${CI_OUT}/pii-tables-dump.sql"
STATE_DUMP="${CI_OUT}/state-db-dump.sql"
BACKEND_LOG="${CI_OUT}/backend-log-dump.txt"
HARP_LOG="${CI_OUT}/harp-log-dump.txt"
COPIES_TEXT="${CI_OUT}/copies-text-dump.txt"
PHP_FOR_NAMES="${CI_OUT}/php-server-names-dump.txt"
NC_LOG_FOR_NAMES="${CI_OUT}/nextcloud-log-names-dump.txt"

if [ "${DB_KIND:-sqlite}" = "mariadb" ]; then
	: "${DB_CONTAINER:?DB_CONTAINER is required on the mariadb leg}"
	docker exec "${DB_CONTAINER}" mariadb-dump -u"${DB_USER}" -p"${DB_PASS}" \
		--single-transaction --skip-extended-insert "${DB_NAME}" > "${DB_DUMP}"
	mapfile -t pii_tables < <(db_query "SHOW TABLES LIKE 'oc\\_pii\\_%'")
	[ "${#pii_tables[@]}" -ge 1 ] || fail "no oc_pii_* table found"
	docker exec "${DB_CONTAINER}" mariadb-dump -u"${DB_USER}" -p"${DB_PASS}" \
		--single-transaction --skip-extended-insert "${DB_NAME}" "${pii_tables[@]}" > "${PII_DUMP}"
else
	python3 - "${DB_FILE}" "${DB_DUMP}" "${PII_DUMP}" <<'PY'
import sqlite3, sys
connection = sqlite3.connect(sys.argv[1], timeout=15)
with open(sys.argv[2], "w", encoding="utf-8") as whole:
    for line in connection.iterdump():
        whole.write(line + "\n")
tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'oc!_pii!_%' ESCAPE '!'")]
if not tables:
    sys.exit("no oc_pii_* table found")
with open(sys.argv[3], "w", encoding="utf-8") as pii:
    for table in tables:
        # The table name stands in the dump even without rows (checked below).
        pii.write("-- table " + table + "\n")
        for row in connection.execute(f'SELECT * FROM "{table}"'):
            pii.write(table + " " + repr(row) + "\n")
PY
fi
docker logs "${BACKEND_CONTAINER}" > "${BACKEND_LOG}" 2>&1
docker logs "${HARP_CONTAINER}" > "${HARP_LOG}" 2>&1
docker exec -i "${BACKEND_CONTAINER}" python3 - > "${STATE_DUMP}" <<'PY'
import os, sqlite3, sys
path = os.path.join(os.environ["APP_PERSISTENT_STORAGE"], "state.db")
if not os.path.isfile(path):
    sys.exit("state.db is missing")
for line in sqlite3.connect(path, timeout=15).iterdump():
    print(line)
PY

: > "${COPIES_TEXT}"
copies=0
for copy in "${CI_OUT}"/copy-*.pdf; do
	[ -s "${copy}" ] || continue
	text="${CI_OUT}/$(basename "${copy}" .pdf).canary-dump.txt"
	python3 "${CI_DIR}/pdf_text.py" "${copy}" > "${text}"
	# Positive control per copy: the reader does read its text.
	grep -qF 'Placeholder from PII Redaction' "${text}" || fail "positive control failed: no text read from $(basename "${copy}")"
	cat "${text}" >> "${COPIES_TEXT}"
	copies=$((copies + 1))
done
[ "${copies}" -ge "${EXPECTED_COPIES}" ] || fail "${copies} copies found in ci/out, expected ${EXPECTED_COPIES} from ci/flow.sh and ci/hints.sh"

[ -s "${PHP_SERVER_LOG}" ] || fail "the PHP server log ${PHP_SERVER_LOG} is missing or empty"
# A server that logged nothing has no nextcloud.log: an empty stand-in in ci/out.
NC_LOG="${DATA_DIR}/nextcloud.log"
if [ ! -f "${NC_LOG}" ]; then
	: > "${CI_OUT}/nextcloud-log-empty-dump.txt"
	NC_LOG="${CI_OUT}/nextcloud-log-empty-dump.txt"
fi
# 5. The log level the scan relies on, and the info lines of the app in it.
loglevel=$(occ config:system:get loglevel || true)
[ "${loglevel}" = "1" ] || fail "nextcloud.log runs at loglevel '${loglevel}', the scan expects 1 (info, set by deploy-harp.yml)"
# The scan needs the whole log in one file. At loglevel 1 the CI log passes
# the default log_rotate_size (100 MiB) within the run, and the background job
# OC\Log\Rotate then moves it to nextcloud.log.1 (run 43624117588, stable33
# arm64: rotated at 19:05:07, the info lines of the app were all in .1).
# deploy-harp.yml turns rotation off (0); both are checked here.
rotate_size=$(occ config:system:get log_rotate_size || true)
[ "${rotate_size}" = "0" ] || fail "log_rotate_size is '${rotate_size}', the scan expects 0 (no rotation, set by deploy-harp.yml)"
[ ! -e "${DATA_DIR}/nextcloud.log.1" ] || fail "nextcloud.log was rotated, the scan would miss the lines in nextcloud.log.1"
info_lines=$(python3 - "${NC_LOG}" <<'PY'
import json, sys
count = 0
with open(sys.argv[1], encoding="utf-8", errors="replace") as source:
    for line in source:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("level") == 1 and str(entry.get("message", "")).startswith("PII Redaction: "):
            count += 1
print(count)
PY
)
[ "${info_lines}" -ge 1 ] || fail "positive control failed: nextcloud.log carries no info line of the app at loglevel 1"
echo "positive control: nextcloud.log carries ${info_lines} info lines of the app"

for dump in "${DB_DUMP}" "${PII_DUMP}" "${STATE_DUMP}" "${BACKEND_LOG}" "${HARP_LOG}"; do
	[ -s "${dump}" ] || fail "$(basename "${dump}") is empty, the scan would prove nothing"
done
echo "dumps: database $(wc -l < "${DB_DUMP}") lines, pii tables $(wc -l < "${PII_DUMP}"), state.db $(wc -l < "${STATE_DUMP}"), container log $(wc -l < "${BACKEND_LOG}"), HaRP log $(wc -l < "${HARP_LOG}"), nextcloud.log $(wc -l < "${NC_LOG}"), PHP server log $(wc -l < "${PHP_SERVER_LOG}"), copies ${copies}"

# -- 3. the canary nowhere -------------------------------------------------------------

hits=0
# hits_in <needle> <file...>: counts and names the files, never prints a line.
hits_in() {
	local needle="$1" file count
	shift
	for file in "$@"; do
		count=$(grep -aciF -- "${needle}" "${file}" || true)
		if [ "${count}" != "0" ]; then
			echo "HIT: '${needle}' in ${count} lines of $(basename "${file}")" >&2
			hits=$((hits + 1))
		fi
	done
}

shopt -s nullglob
uploaded=("${CI_OUT}"/*.json "${CI_OUT}"/*.log)
shopt -u nullglob
copy_files=("${CI_OUT}"/copy-*.pdf)
canary_targets=("${DB_DUMP}" "${PII_DUMP}" "${STATE_DUMP}" "${BACKEND_LOG}" "${HARP_LOG}" "${NC_LOG}"
	"${PHP_SERVER_LOG}" "${COPIES_TEXT}" "${copy_files[@]}" "${uploaded[@]}")
hits_in "${CANARY}" "${canary_targets[@]}"
hits_in "${CANARY_HEX}" "${DB_DUMP}" "${PII_DUMP}" "${STATE_DUMP}"
[ "${hits}" = "0" ] || fail "the canary stands in ${hits} places"
echo "ok: the canary is in none of ${#canary_targets[@]} files"

# -- 4. the test file names nowhere they do not belong ----------------------------------

for name in 'Bescheid 2026-114' 'Antrag' 'Vermerk'; do
	grep -aqF "${name}" "${DB_DUMP}" || fail "positive control failed: '${name}' is not in the database dump (oc_filecache)"
done
echo "positive control: the database dump carries all three test file names"

# ci/names_filter.py (self test: backend/tests/test_ci_names_filter.py) takes
# out the requests of the test client and the Sabre NotFound of a 404 that a
# test asked for on purpose, nothing else; it prints both numbers.
read -r excluded_php notfound_php < <(python3 "${CI_DIR}/names_filter.py" php "${PHP_SERVER_LOG}" "${PHP_FOR_NAMES}")
read -r excluded_nc notfound_nc < <(python3 "${CI_DIR}/names_filter.py" nextcloud "${NC_LOG}" "${NC_LOG_FOR_NAMES}")
if [ -z "${notfound_nc}" ] || [ -z "${notfound_php}" ]; then
	fail "ci/names_filter.py gave no counts"
fi
echo "request lines taken out of the name search: PHP server log ${excluded_php}, nextcloud.log url fields ${excluded_nc}"
echo "NotFound of a test 404 taken out: PHP server log ${notfound_php}, nextcloud.log ${notfound_nc}"

hits=0
for name in "${NAMES[@]}"; do
	hits_in "${name}" "${BACKEND_LOG}" "${HARP_LOG}" "${PHP_FOR_NAMES}" "${NC_LOG_FOR_NAMES}" "${PII_DUMP}" "${STATE_DUMP}"
done
[ "${hits}" = "0" ] || fail "a test file name stands in ${hits} places"
echo "ok: no test file name in the container log, the HaRP log, the PHP server log, nextcloud.log, the oc_pii_* rows or state.db"

# -- 6. the volume after the last purge (plan 03-15) ------------------------------------------

# The hint rows are in the scan of the oc_pii_* rows above, by name.
grep -q 'oc_pii_job_hints' "${PII_DUMP}" || fail "oc_pii_job_hints is not in the dump of the oc_pii_* tables"
[ -s "${CI_OUT}/hints-ok" ] \
	|| fail "ci/out/hints-ok is missing: without ci/hints.sh the volume search has no positive control in this run"
# The same search as ci/hints.sh, loaded from it and not copied: canary_outside
# runs canary_hit_files with utf8 and with utf32le over the whole volume.
HINTS_SOURCE_ONLY=1
# shellcheck source=ci/hints.sh
. "${CI_DIR}/hints.sh"
unset HINTS_SOURCE_ONLY
VOLUME=$(docker exec "${BACKEND_CONTAINER}" printenv APP_PERSISTENT_STORAGE)
[ -n "${VOLUME}" ] || fail "the container names no APP_PERSISTENT_STORAGE"
open_statuses="'queued','analyzing','confirm','review','approved','applying','verified'"
held=$(db_query "SELECT id FROM oc_pii_jobs WHERE status IN (${open_statuses}) OR task = 'purge'" | tr '\n' ' ')
outside=$(canary_outside "${VOLUME}" "${held}" docker exec "${BACKEND_CONTAINER}")
[ "${outside}" = "0" ] || fail "the canary stands in ${outside} files of the volume outside a held job"
echo "ok: the canary is in no file of the volume outside the $(wc -w <<< "${held}" | tr -d ' ') held jobs (UTF-8 and UTF-32LE)"
echo "canary done"
