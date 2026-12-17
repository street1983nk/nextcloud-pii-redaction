#!/usr/bin/env bash
# Build the PHP app and put it into the local Nextcloud container (pii-nc).
#
# Before this script the PHP half went into the container by hand, with a
# docker cp per changed directory. That hid a trap: Nextcloud hangs a cache
# buster on every app asset and ships the file with
# Cache-Control: max-age=15778463, and both halves of that buster are made of
# versions, not of content (lib/private/TemplateLayout.php):
#   * a stylesheet gets the first eight characters of md5(<version of
#     appinfo/info.xml>), read out of the file on every request,
#   * a script gets the instance wide version hash, the first eight characters
#     of md5(<installed version of every app> + <server version>), so it moves
#     only once the new version has reached oc_appconfig installed_version.
# As long as the version stays the same, the URL stays the same, so a browser
# profile that saw an older build keeps serving that build for half a year. On
# 17.12.2026 a hand measurement blamed the product for two defects that only
# existed in the cached bundle.
#
# So every local deploy raises the version, and the raise happens here, in the
# one step that copies the app, where it cannot be forgotten.
#
# The form of the raise, and why: the release version in php/appinfo/info.xml
# is NOT touched. The script stages a copy of the app under ci/out/ and writes
# <release>.<build> into that copy only, counting the build up from what the
# container currently reports (0.1.0 -> 0.1.0.1 -> 0.1.0.2 ...).
#   * The release version stays what the repository says, so there is nothing
#     to remove before a store release and no commit that could carry a dev
#     number into a tag.
#   * scripts/release/store-archive.sh copies php/appinfo/info.xml byte for
#     byte out of the working tree, and the lockstep gate
#     (backend/tests/test_lockstep_versions.py) compares that same file with
#     backend/appinfo/info.xml and backend/pyproject.toml and demands the
#     three-group semver shape of the store schema. A fourth group in the
#     working tree would break both; in a staged copy neither sees it.
#   * The build number counts UP, so the instance treats the deploy as an
#     update and really runs the migrations of the app, like a production
#     update does. A prerelease tail (0.1.0-dev.3) would keep the semver shape
#     but compares LOWER than 0.1.0, so Nextcloud would read every deploy as a
#     downgrade and skip the migrations.
#
# usage: ci/deploy-php.sh [--no-build]
#   --no-build   skip "npm run build" and deploy the bundles that are there
# Environment: NC_CONTAINER (pii-nc), NC_WEB_ROOT (/var/www/html).
set -euo pipefail

# Git Bash turns a /var/... argument of docker into a Windows path and has
# already written a stray "C:" directory into the web root of the container.
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'

CI_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CI_OUT="${CI_DIR}/out"
REPO="$(cd "${CI_DIR}/.." && pwd)"
APP_ID=pii_redaction
CONTAINER="${NC_CONTAINER:-pii-nc}"
WEB_ROOT="${NC_WEB_ROOT:-/var/www/html}"
APP_PATH="${WEB_ROOT}/custom_apps/${APP_ID}"
STAGE="${CI_OUT}/php-deploy"

build=1
case "${1:-}" in
	--no-build) build=0 ;;
	"") ;;
	*)
		echo "usage: ci/deploy-php.sh [--no-build]" >&2
		exit 1
		;;
esac

fail() {
	echo "FAIL: $*" >&2
	exit 1
}

version_of() {
	sed -n 's|.*<version>\([^<]*\)</version>.*|\1|p' | head -n 1
}

# The cache buster Nextcloud hangs on the stylesheets of this version.
buster_of() {
	printf '%s' "$1" | md5sum | cut -c1-8
}

# docker on Windows wants a Windows path for the source of a copy, while the
# destination inside the container must stay untouched (MSYS_NO_PATHCONV).
host_path() {
	if command -v cygpath > /dev/null 2>&1; then
		cygpath -m "$1"
	else
		printf '%s' "$1"
	fi
}

docker inspect --format '{{.State.Running}}' "${CONTAINER}" > /dev/null 2>&1 \
	|| fail "the container ${CONTAINER} is not there, start the local stack first"

release=$(version_of < "${REPO}/php/appinfo/info.xml")
[[ "${release}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] \
	|| fail "php/appinfo/info.xml states the version '${release}', which is not a release version"

# What the container serves right now, so the new number is one more and the
# proof has a before value. An app that is not there yet starts at build 1.
installed=$(docker exec "${CONTAINER}" sh -c "cat '${APP_PATH}/appinfo/info.xml' 2> /dev/null" | version_of || true)
build_number=1
if [ -n "${installed}" ]; then
	case "${installed}" in
		"${release}".*)
			tail_number="${installed##*.}"
			[[ "${tail_number}" =~ ^[0-9]+$ ]] \
				|| fail "the container states the version '${installed}', which this script did not write"
			build_number=$((tail_number + 1))
			;;
		"${release}") build_number=1 ;;
		*) build_number=1 ;;
	esac
fi
deployed="${release}.${build_number}"

echo "before: container ${CONTAINER} serves version '${installed:-none}', stylesheets at ?v=$(buster_of "${installed:-none}")"
echo "after:  version ${deployed}, stylesheets at ?v=$(buster_of "${deployed}")"

if [ "${build}" = "1" ]; then
	(cd "${REPO}/php" && npm run build)
fi
[ -s "${REPO}/php/js/${APP_ID}-init.mjs" ] \
	|| fail "php/js/${APP_ID}-init.mjs is missing or empty; run npm ci && npm run build in php/ first"

# Staged like the store archive does it: an include list, so a new directory
# in php/ has to be named here before it reaches the instance.
rm -rf "${STAGE}"
mkdir -p "${STAGE}/${APP_ID}"
for directory in appinfo lib templates js css img l10n; do
	cp -R "${REPO}/php/${directory}" "${STAGE}/${APP_ID}/${directory}"
done
find "${STAGE}/${APP_ID}" -name '.gitkeep' -delete

staged_info="${STAGE}/${APP_ID}/appinfo/info.xml"
sed -i "s|<version>[^<]*</version>|<version>${deployed}</version>|" "${staged_info}"
if [ "$(grep -c "<version>${deployed}</version>" "${staged_info}")" != "1" ] \
	|| [ "$(grep -c '<version>' "${staged_info}")" != "1" ]; then
	fail "${staged_info} does not carry exactly one version element with ${deployed}"
fi
if cmp -s "${REPO}/php/appinfo/info.xml" "${staged_info}"; then
	fail "the staged info.xml still states the release version, the raise did not happen"
fi

# A fresh directory and not an overlay: a file deleted in the working tree has
# to disappear from the instance too, or the next measurement reads code that
# is no longer in the repository.
docker exec "${CONTAINER}" rm -rf "${APP_PATH}.new" "${APP_PATH}.old"
docker cp "$(host_path "${STAGE}/${APP_ID}")" "${CONTAINER}:${APP_PATH}.new"
docker exec "${CONTAINER}" sh -c \
	"chown -R www-data:www-data '${APP_PATH}.new' && if [ -d '${APP_PATH}' ]; then mv '${APP_PATH}' '${APP_PATH}.old'; fi && mv '${APP_PATH}.new' '${APP_PATH}' && rm -rf '${APP_PATH}.old'"

# The version in info.xml is now ahead of oc_appconfig installed_version, so
# the instance reports "upgrade required" and shows the maintenance page until
# the app migrations have run. Exit 3 is "nothing to update".
status=0
docker exec -u www-data "${CONTAINER}" php occ upgrade --no-interaction || status=$?
[ "${status}" = "0" ] || [ "${status}" = "3" ] || fail "occ upgrade ended with ${status}"
docker exec -u www-data "${CONTAINER}" php occ app:enable "${APP_ID}" > /dev/null

served=$(docker exec "${CONTAINER}" sh -c "cat '${APP_PATH}/appinfo/info.xml'" | version_of)
[ "${served}" = "${deployed}" ] || fail "the container states '${served}' after the deploy, expected '${deployed}'"
listed=$(docker exec -u www-data "${CONTAINER}" php occ app:list --output=json \
	| sed -n "s|.*\"${APP_ID}\":\"\([^\"]*\)\".*|\1|p" | head -n 1)
echo "deployed ${APP_ID} ${deployed} into ${CONTAINER} (occ app:list says '${listed:-unknown}')"
echo "stylesheets now answer at ?v=$(buster_of "${deployed}")-<theming cache buster>, and the scripts at the new instance version hash, so no browser serves the old bundle"
