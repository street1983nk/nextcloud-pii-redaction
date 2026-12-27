"""Triggers, size and secret reach of the workflows, read as text.

- Every workflow file stays under GitHub's 500 KB cap (Findling plan 41-08: a
  larger file is refused before any job starts).
- A push block names branches or tags, and every tag pattern is the release
  pattern, so no stray tag starts a workflow (Findling plan 31-01).
- release.yml and store-submit.yml have no pull_request trigger: that absence
  is what keeps the signing key and the store token away from forks.
- store-submit.yml runs by hand only.
- Only those two files name the signing key or the store token.
- The ExApp half lives in backend/: python.yml runs its gates there, docker.yml
  builds the image out of it, deploy-harp.yml builds the same context, and
  Dependabot watches the Dockerfile and the uv lock file there and the npm
  trees under php/ and ci/playwright/.
- No workflow or script writes to a pull request (gh pr comment, edit, review),
  and nothing that names nextcloud/app-certificate-requests runs a writing gh
  command: the certificate request is read with gh pr view only (owner rule).
"""

import functools
import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

from pii_redaction_backend import APP_ID
from tests.conftest import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github" / "workflows"
CAP_BYTES = 500 * 1024
RELEASE_TAG = "'v[0-9]+.[0-9]+.[0-9]+'"
SECRET_HOLDERS = frozenset({"release.yml", "store-submit.yml"})
REQUIRED = (
    "python.yml",
    "php.yml",
    "docker.yml",
    "release.yml",
    "store-submit.yml",
    "deploy-harp.yml",
    "security.yml",
    "sandbox.yml",
    "gate.yml",
    "annotate.yml",
)


def workflow_files() -> list[Path]:
    return sorted(WORKFLOWS.glob("*.yml"))


def on_block(source: str) -> str:
    """The text of the top level on: block."""
    match = re.search(r"^on:\n(.*?)(?=^\S)", source, re.MULTILINE | re.DOTALL)
    assert match is not None
    return match.group(1)


def tag_patterns(source: str) -> list[str]:
    block = on_block(source)
    tags = re.search(r"^ {4}tags:\n((?: {6}- .*\n)+)", block, re.MULTILINE)
    return [line.strip()[2:] for line in tags.group(1).splitlines()] if tags else []


def test_the_required_workflows_exist() -> None:
    names = {path.name for path in workflow_files()}

    assert set(REQUIRED) <= names


def test_every_workflow_is_under_the_size_cap() -> None:
    assert [path.name for path in workflow_files() if path.stat().st_size >= CAP_BYTES] == []


def test_push_blocks_name_branches_or_release_tags_only() -> None:
    for path in workflow_files():
        source = path.read_text(encoding="utf-8")
        block = on_block(source)
        if "  push:" not in block:
            continue
        assert re.search(r"^ {4}(branches|tags):", block, re.MULTILINE), path.name
        assert all(pattern == RELEASE_TAG for pattern in tag_patterns(source)), path.name


def test_the_security_scans_run_on_main_and_on_the_phase_branches() -> None:
    """A phase lives on its branch for weeks without a pull request: a scan
    that runs on main only lets a new dependency through unaudited."""
    block = on_block((WORKFLOWS / "security.yml").read_text(encoding="utf-8"))
    push = block.split("  push:\n", 1)[1]
    branches = re.search(r"^ {4}branches:\n((?: {6}- .*\n)+)", push, re.MULTILINE)
    assert branches is not None
    names = {line.strip()[2:].strip("'\"") for line in branches.group(1).splitlines()}

    assert "**" in names or {"main", "phase-*"} <= names


def test_the_signing_workflows_cannot_be_started_from_a_pull_request() -> None:
    for name in SECRET_HOLDERS:
        assert "pull_request" not in on_block((WORKFLOWS / name).read_text(encoding="utf-8")), name


def test_the_store_submission_runs_by_hand_only() -> None:
    block = on_block((WORKFLOWS / "store-submit.yml").read_text(encoding="utf-8"))

    assert re.findall(r"^ {2}(\w+):", block, re.MULTILINE) == ["workflow_dispatch"]


def test_only_the_signing_workflows_name_the_key_or_the_store_token() -> None:
    for path in workflow_files():
        source = path.read_text(encoding="utf-8")
        if path.name not in SECRET_HOLDERS:
            assert "APP_PRIVATE_KEY" not in source, path.name
            assert "APPSTORE_TOKEN" not in source, path.name


def test_the_signing_workflows_refuse_other_repositories() -> None:
    # One repository carries both halves; its name follows the PHP app.
    repository = "street1983nk/nextcloud-pii-redaction"
    for name in SECRET_HOLDERS:
        assert f'"{repository}"' in (WORKFLOWS / name).read_text(encoding="utf-8"), name


def test_the_store_submission_checks_the_image_before_it_submits() -> None:
    source = (WORKFLOWS / "store-submit.yml").read_text(encoding="utf-8")

    assert source.index("imagetools inspect") < source.index("api/v1/apps/releases")
    assert "docker logout ghcr.io" in source


def test_the_tag_pattern_parser_sees_a_stray_pattern() -> None:
    sample = "on:\n  push:\n    tags:\n      - 'v[0-9]+.[0-9]+.[0-9]+'\n      - 'source-*'\njobs:\n"

    assert tag_patterns(sample) == [RELEASE_TAG, "'source-*'"]


def backend_findings(sources: dict[str, str]) -> list[str]:
    """Every place where a workflow or Dependabot misses the backend/ or php/ half."""
    findings = []
    python = sources.get("python.yml", "")
    if not re.search(r"^defaults:\n  run:\n    working-directory: backend$", python, re.MULTILINE):
        findings.append("python.yml does not run in backend/")
    docker = sources.get("docker.yml", "")
    if "context: backend\n" not in docker or "file: backend/Dockerfile\n" not in docker:
        findings.append("docker.yml does not build out of backend/")
    if f"IMAGE: ghcr.io/street1983nk/{APP_ID}\n" not in docker:
        findings.append("docker.yml does not push the backend image")
    harp = sources.get("deploy-harp.yml", "")
    if f"BACKEND_APP_ID: {APP_ID}\n" not in harp or "./app-src/backend\n" not in harp:
        findings.append("deploy-harp.yml does not deploy the backend")
    dependabot = sources.get("dependabot.yml", "")
    for ecosystem, directory in (
        ("docker", "/backend"),
        ("uv", "/backend"),
        ("npm", "/php"),
        ("npm", "/ci/playwright"),
    ):
        if not re.search(rf'package-ecosystem: {ecosystem}\n(?:    #.*\n)*    directory: "{directory}"', dependabot):
            findings.append(f"dependabot {ecosystem} does not watch {directory}")
    return findings


def real_sources() -> dict[str, str]:
    sources = {path.name: path.read_text(encoding="utf-8") for path in workflow_files()}
    sources["dependabot.yml"] = (REPO_ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    return sources


def test_workflows_and_dependabot_work_on_both_halves() -> None:
    assert backend_findings(real_sources()) == []


def test_the_backend_rule_fires_on_the_old_root_layout() -> None:
    old = {
        name: source.replace("working-directory: backend", "working-directory: .")
        .replace("context: backend", "context: .")
        .replace("./app-src/backend", "./app-src")
        .replace('"/backend"', '"/"')
        .replace('"/php"', '"/"')
        .replace('"/ci/playwright"', '"/"')
        for name, source in real_sources().items()
    }

    assert backend_findings(old) == [
        "python.yml does not run in backend/",
        "docker.yml does not build out of backend/",
        "deploy-harp.yml does not deploy the backend",
        "dependabot docker does not watch /backend",
        "dependabot uv does not watch /backend",
        "dependabot npm does not watch /php",
        "dependabot npm does not watch /ci/playwright",
    ]


# Writing gh commands. The words are split, so this file does not carry them
# whole; it is not scanned anyway (only .github, scripts and ci are).
PR_WRITE = re.compile(r"\bgh\s+pr\s+(?:" + "comm" + "ent|ed" + "it|rev" + r"iew)\b")
GH_WRITE = re.compile(
    r"\bgh\s+(?:"
    r"(?:pr|issue)\s+(?:comment|edit|review|create|close|reopen|merge|lock|delete)\b"
    r"|api\b[^\n]*(?:-X|--method)\s*(?:POST|PATCH|PUT|DELETE)\b"
    r"|api\b[^\n]*\s(?:-f|-F|--field|--raw-field|--input)\s"
    r")"
)
CERTIFICATE_REPOSITORY = "app-certificate" + "-requests"
SCANNED_DIRECTORIES = (".github", "scripts", "ci")


def gh_write_findings(name: str, source: str) -> list[str]:
    """A pull request write anywhere, or any gh write in a file that names the certificate repository."""
    findings = [f"{name}: {match.group(0)}" for match in PR_WRITE.finditer(source)]
    if CERTIFICATE_REPOSITORY in source:
        findings += [
            f"{name}: {match.group(0)} next to {CERTIFICATE_REPOSITORY}" for match in GH_WRITE.finditer(source)
        ]
    return findings


def scanned_files() -> list[Path]:
    """Every text file under .github, scripts and ci (the ones that exist)."""
    return sorted(
        path
        for directory in SCANNED_DIRECTORIES
        if (REPO_ROOT / directory).is_dir()
        for path in (REPO_ROOT / directory).rglob("*")
        if path.is_file()
        and "node_modules" not in path.parts
        and "__pycache__" not in path.parts
        and path.suffix not in {".png", ".svg", ".pyc"}
    )


def read_text_or_none(path: Path) -> str | None:
    """The text of a file, or None when it is not text at all.

    A build leaves real documents under ci/out (a .docx of the corpus, a .pdf), and those bytes are
    not UTF-8. They cannot carry a workflow line either, so the scan steps over them instead of
    dying on the first one and judging nothing.
    """
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def test_no_workflow_or_script_writes_to_a_pull_request_or_the_certificate_request() -> None:
    files = scanned_files()
    assert len(files) >= 5, "the scan found almost nothing, so it would judge nothing"

    findings = []
    read = 0
    for path in files:
        source = read_text_or_none(path)
        if source is None:
            continue
        read += 1
        findings += gh_write_findings(path.relative_to(REPO_ROOT).as_posix(), source)

    assert read >= 5, "every file was skipped as binary, so the scan judged nothing"
    assert findings == []


def test_the_gh_write_rule_fires_on_a_mutated_sample() -> None:
    comment = "gh pr " + "comm" + "ent 1419 --body x"
    api_post = f"gh api repos/nextcloud/{CERTIFICATE_REPOSITORY}/issues/1419/comments -X POST"

    assert gh_write_findings("s", comment) == ["s: gh pr " + "comm" + "ent"]
    assert gh_write_findings("s", api_post) == [f"s: {api_post} next to {CERTIFICATE_REPOSITORY}"]
    assert gh_write_findings("s", f"gh pr view 1419 --repo nextcloud/{CERTIFICATE_REPOSITORY}") == []
    assert gh_write_findings("s", "gh pr view 12 --json state") == []


# -- deploy-harp.yml: seven legs and a fixed order of checks (plan 15) ------------

DEPLOY = "deploy-harp.yml"
LEGS = frozenset(
    {(f"stable{major}", runner, "sqlite") for major in (33, 34, 35) for runner in ("ubuntu-24.04", "ubuntu-24.04-arm")}
    | {("stable35", "ubuntu-24.04", "mariadb")}
)
# Every check of the run, in the order the workflow has to call them: the
# fixtures and the seed, the core path per format and language, the refusals
# of plan 02-23, the check scripts of plan 17, Playwright of plan 16, the
# hints end to end of plan 03-15 (before the canary, which asks for its marker),
# the measurement, the canary last.
CHECK_ORDER = (
    "ci/make_fixtures.py",
    "ci/seed.sh",
    "ci/flow.sh pdf alice",
    "ci/flow.sh docx alice",
    "ci/flow.sh odt alice",
    "ci/flow.sh pdf elke",
    "ci/flow.sh pdf fleur",
    "ci/flow.sh pdf greta",
    "ci/refusals.sh",
    "ci/rights.sh",
    "ci/stale.sh",
    "ci/queue.sh",
    "ci/routes.sh",
    "npx playwright test",
    "ci/hints.sh",
    "ci/measure.sh",
    "ci/canary.sh",
)
# The scripts of the drift steps, which run after the canary on purpose.
DRIFT_SCRIPTS = ("ci/redeploy.sh", "ci/admin-state.sh", "ci/lib.sh")
_JOB_START = re.compile(r"^ {2}([\w-]+):\n", re.MULTILINE)
_LEG_START = re.compile(r"^ {10}- server-version: (\S+)$")
_LEG_FIELD = re.compile(r"^ {12}([\w-]+): (.+)$")


def job_text(source: str, name: str) -> str:
    """The text of one job of the jobs: block, up to the next job; empty when absent."""
    jobs = source.find("\njobs:\n")
    starts = [match for match in _JOB_START.finditer(source) if match.start() > jobs >= 0]
    for index, match in enumerate(starts):
        if match.group(1) == name:
            end = starts[index + 1].start() if index + 1 < len(starts) else len(source)
            return source[match.start() : end]
    return ""


def matrix_legs(source: str) -> list[tuple[str, str, str]]:
    """(server, runner, database) of every include entry, in file order."""
    legs: list[dict[str, str]] = []
    for line in source.splitlines():
        start = _LEG_START.match(line)
        if start:
            legs.append({"server-version": start.group(1)})
            continue
        field = _LEG_FIELD.match(line)
        if field and legs:
            legs[-1][field.group(1)] = field.group(2).strip("'\"")
        elif legs and not line.startswith(" " * 12):
            break
    return [(leg["server-version"], leg.get("runner", ""), leg.get("database", "")) for leg in legs]


def _env_blocks(source: str) -> str:
    """The workflow env and the job env, the places where the runner context does not exist."""
    top = re.search(r"^env:\n(.*?)(?=^\S)", source, re.MULTILINE | re.DOTALL)
    job = re.search(r"^ {4}env:\n((?: {6}.*\n)+)", source, re.MULTILINE)
    return (top.group(1) if top else "") + (job.group(1) if job else "")


def _without_comments(source: str) -> str:
    """The file without its comment lines: the header names the checks too, in prose."""
    return "".join(line for line in source.splitlines(keepends=True) if not line.lstrip().startswith("#"))


def deploy_findings(source: str) -> list[str]:
    findings = []
    source = _without_comments(source)
    legs = matrix_legs(source)
    if len(legs) != len(set(legs)) or set(legs) != LEGS:
        findings.append(f"the matrix runs {sorted(legs)} instead of the six legs plus the MariaDB leg")
    positions = [source.find(check) for check in CHECK_ORDER]
    for check, position in zip(CHECK_ORDER, positions, strict=True):
        if position < 0:
            findings.append(f"{check} is not called")
    present = [position for position in positions if position >= 0]
    if present != sorted(present):
        findings.append("the checks are not called in the fixed order")
    # The canary is the last check of the main run; only the drift steps of
    # plan 18 follow it (a redeploy replaces the container and its log).
    main_job = job_text(source, "deploy-harp")
    scripts = re.findall(r"ci/[a-z_-]+\.sh", main_job)
    checks = [script for script in scripts if script not in DRIFT_SCRIPTS]
    if not checks or checks[-1] != "ci/canary.sh":
        findings.append("ci/canary.sh is not the last check script")
    canary = main_job.find("ci/canary.sh")
    if any(0 <= main_job.find(script) < canary for script in DRIFT_SCRIPTS):
        findings.append("a drift step runs before ci/canary.sh")
    if "NEXTCLOUD_WORKERS=8" not in source:
        findings.append("the server runs without NEXTCLOUD_WORKERS=8")
    if "repository: nextcloud/notifications\n" not in source:
        findings.append("nextcloud/notifications is not checked out")
    build, move = source.find("npm run build"), source.find("mv app-src/php apps/pii_redaction")
    if build < 0 or move < 0 or build > move:
        findings.append("the PHP app is not built before it is moved into apps/")
    if not re.search(r"'mariadb:[0-9.]+@sha256:[0-9a-f]{64}'", source):
        findings.append("the MariaDB service is not pinned by digest")
    if "--database=mysql" not in source:
        findings.append("the MariaDB leg does not install on MySQL")
    for excluded in ("!app-src/ci/out/*.sql", "!app-src/ci/out/*-dump.*"):
        if excluded not in source:
            findings.append(f"the log artifact does not exclude {excluded[1:]}")
    if "runner." in _env_blocks(source):
        findings.append("the runner context is used in a workflow or job env block")
    return findings


def deploy_source() -> str:
    return (WORKFLOWS / DEPLOY).read_text(encoding="utf-8")


def test_deploy_harp_runs_seven_legs_and_the_checks_in_order() -> None:
    assert matrix_legs(deploy_source())
    assert deploy_findings(deploy_source()) == []


def test_self_the_leg_rule_fires_without_the_mariadb_leg() -> None:
    source = deploy_source()
    mutated = source.replace("            database: mariadb\n", "            database: sqlite\n")

    assert any("MariaDB leg" in finding for finding in deploy_findings(mutated))
    assert len(matrix_legs(source)) == 7


def test_self_the_order_rule_fires_when_the_canary_runs_before_the_measurement() -> None:
    mutated = (
        deploy_source()
        .replace("bash app-src/ci/measure.sh", "bash app-src/ci/MEASURE")
        .replace("bash app-src/ci/canary.sh", "bash app-src/ci/canary.sh\n          bash app-src/ci/measure.sh")
    )

    assert "the checks are not called in the fixed order" in deploy_findings(mutated)
    assert "ci/canary.sh is not the last check script" in deploy_findings(mutated)


def test_self_the_order_rule_fires_when_hints_runs_after_the_canary() -> None:
    """ci/canary.sh asks for the marker of ci/hints.sh, so hints.sh has to run first (03-15)."""
    mutated = (
        deploy_source()
        .replace("bash app-src/ci/hints.sh", "true")
        .replace("bash app-src/ci/canary.sh", "bash app-src/ci/canary.sh\n          bash app-src/ci/hints.sh")
    )

    assert "the checks are not called in the fixed order" in deploy_findings(mutated)
    assert "ci/canary.sh is not the last check script" in deploy_findings(mutated)
    assert "ci/hints.sh is not called" in deploy_findings(deploy_source().replace("bash app-src/ci/hints.sh", "true"))


def test_self_a_missing_check_is_named() -> None:
    mutated = deploy_source().replace("bash app-src/ci/queue.sh", "true")

    assert "ci/queue.sh is not called" in deploy_findings(mutated)


def test_self_workers_notifications_build_digest_and_artifact_rules_fire() -> None:
    mutated = (
        deploy_source()
        .replace("NEXTCLOUD_WORKERS=8", "NEXTCLOUD_WORKERS=4")
        .replace("repository: nextcloud/notifications", "repository: nextcloud/viewer")
        .replace("&& npm run build)", ")")
        .replace("@sha256:c4124d1afa875e47f2892edf26b482fa54f796e2f342d3717a04ca091a22a9bd", "")
        .replace("            !app-src/ci/out/*.sql\n", "")
    )

    assert deploy_findings(mutated) == [
        "the server runs without NEXTCLOUD_WORKERS=8",
        "nextcloud/notifications is not checked out",
        "the PHP app is not built before it is moved into apps/",
        "the MariaDB service is not pinned by digest",
        "the log artifact does not exclude app-src/ci/out/*.sql",
    ]


def test_self_the_runner_context_in_the_job_env_is_found() -> None:
    mutated = deploy_source().replace("      NC_ROOT: ${{ github.workspace }}\n", "      NC_ROOT: ${{ runner.temp }}\n")

    assert deploy_findings(mutated) == ["the runner context is used in a workflow or job env block"]


# -- deploy-harp.yml: upgrade job and drift steps (plan 18) ------------------------

DRIFT_TAGS = ("@patch", "@drift", "@disabled", "@unreachable", "@missing", "@noappapi")
# The five tags whose state is an error: a start there is refused.
ERROR_TAGS = ("@drift", "@disabled", "@unreachable", "@missing", "@noappapi")
UPGRADE_LEGS = frozenset(
    {
        ("stable33", "ubuntu-24.04", ""),
        ("stable34", "ubuntu-24.04", ""),
        ("stable35", "ubuntu-24.04", ""),
        ("stable35", "ubuntu-24.04-arm", ""),
    }
)
# What the upgrade job does, in this order (pitfalls 7, 9 and D).
UPGRADE_ORDER = (
    "repository: nextcloud/viewer",
    "<version>${PREV_VERSION}</version>",
    '--info-xml "${RUNNER_TEMP}/info-prev.xml"',
    "ci/seed.sh",
    'wait_status alice "${job}" review',
    "STATE_DB_INODE=",
    "./occ upgrade",
    "app_api:app:update",
    'test "${inode}" = "${STATE_DB_INODE}"',
    "ci/routes.sh",
    '${APP_PATH}/review/${UPGRADE_JOB}"',
)
# At the top level of a script only: a check inside a function (DB_FILE of
# db_query) belongs to that function and is set by the script itself.
_REQUIRED_VARIABLE = re.compile(r'^:\s*"\$\{([A-Z_]+):\?', re.MULTILINE)
_STEP_START = re.compile(r"^ {6}- name: ", re.MULTILINE)


def steps_of(job: str) -> list[str]:
    """The text of every step of one job, from its - name: to the next."""
    starts = [match.start() for match in _STEP_START.finditer(job)]
    return [job[start:end] for start, end in zip(starts, [*starts[1:], len(job)], strict=True)]


def upgrade_findings(source: str) -> list[str]:
    source = _without_comments(source)
    findings = []
    if len(re.findall(r"^ {2}upgrade:\n", source, re.MULTILINE)) != 1:
        return ["there is not exactly one job upgrade"]
    job = job_text(source, "upgrade")
    legs = matrix_legs(job)
    if len(legs) != len(set(legs)) or set(legs) != UPGRADE_LEGS:
        findings.append(f"the upgrade job runs {sorted(legs)} instead of 33, 34, 35 on amd64 and 35 on arm64")
    if "ref: ${{ matrix.server-version }}\n          path: apps/viewer" not in job:
        findings.append("the upgrade job does not check out viewer in the branch of its server version")
    if "PREV_VERSION: '0.0.1'" not in job:
        findings.append("the upgrade job does not start at 0.0.1")
    positions = [job.find(mark) for mark in UPGRADE_ORDER]
    for mark, position in zip(UPGRADE_ORDER, positions, strict=True):
        if position < 0:
            findings.append(f"the upgrade job lacks {mark}")
    present = [position for position in positions if position >= 0]
    if present != sorted(present):
        findings.append("the upgrade job does not run its steps in the fixed order")
    for mark, what in (
        ("0|3)", "accepts no exit 3 of occ upgrade"),
        ("installed=$(./occ config:app:get pii_redaction installed_version)", "does not read installed_version"),
        ('test "${installed}" = "${CURR_VERSION}"', "does not check that installed_version moved"),
        ('test "${created}" = "${VOLUME_CREATED}"', "does not compare the CreatedAt of the volume"),
        ('cmp "${CI_OUT}/upgrade-job-before.tsv"', "does not compare the job row in oc_pii_jobs"),
        ('cmp "${CI_OUT}/upgrade-volume-before.txt"', "does not compare the job in state.db and its page image"),
    ):
        if mark not in job:
            findings.append(f"the upgrade job {what}")
    return findings


def drift_findings(source: str) -> list[str]:
    source = _without_comments(source)
    findings = []
    called = re.findall(r"--grep (@\w+)", source)
    for tag in DRIFT_TAGS:
        if called.count(tag) != 1:
            findings.append(f"{tag} is called {called.count(tag)} times with --grep, not once")
    steps = steps_of(job_text(source, "deploy-harp"))
    canary = next((index for index, step in enumerate(steps) if "ci/canary.sh" in step), -1)
    for tag in DRIFT_TAGS:
        holding = [index for index, step in enumerate(steps) if f"--grep {tag}" in step]
        if not holding:
            continue
        index = holding[0]
        step = steps[index]
        if index < canary:
            findings.append(f"the step of {tag} runs before ci/canary.sh")
        if tag in ERROR_TAGS and (
            'test "${code}" = "503"' not in step or "'.reason == \"backend_unavailable\"'" not in step
        ):
            findings.append(f"the step of {tag} does not check 503 backend_unavailable")
        if tag in ("@patch", "@drift") and "PII_BACKEND_VERSION=" not in step:
            findings.append(f"the step of {tag} does not name PII_BACKEND_VERSION")
        if tag == "@patch" and 'start_job alice "${file}" 201' not in step:
            findings.append("the step of @patch does not show that a start works")
    companion = [step for step in steps if "app:disable pii_redaction" in step]
    if len(companion) != 1:
        findings.append("no single step disables the PHP app")
    else:
        step = companion[0]
        for mark, what in (
            ('\'"companion": "missing"\'', "does not wait for companion missing in the container log"),
            ('\'"companion": "ok"\'', "has no positive control of the log line"),
            ("seq 1 30", "does not wait at most 60 s"),
            ('test "${status}" = "queued"', "does not read the job as queued"),
            ("app:enable pii_redaction", "does not enable the PHP app again"),
        ):
            if mark not in step:
                findings.append(f"the companion step {what}")
    return findings


def required_variables(script: str) -> list[str]:
    """The variables a script stops without: ': "${NAME:?...}"' at the top level."""
    return sorted(set(_REQUIRED_VARIABLE.findall(script)))


def unset_variable_findings(workflow: str, scripts: list[str]) -> list[str]:
    """Every required variable of the scripts is set in the workflow (pitfall 8)."""
    code = _without_comments(workflow)
    findings = []
    for name in sorted({name for script in scripts for name in required_variables(script)}):
        if not re.search(rf"^\s+{name}: |echo \"{name}=", code, re.MULTILINE):
            findings.append(f"{name} is required by a drift script and set nowhere in the workflow")
    return findings


def loglevel_findings(workflow: str, canary: str, php_sources: list[str]) -> list[str]:
    """Owner 14.11.2026: loglevel 1 in CI before the canary, never debug, never in the app."""
    code = _without_comments(workflow)
    main_job = job_text(code, "deploy-harp")
    findings = []
    setting = main_job.find("config:system:set loglevel --value=1 --type=integer")
    if setting < 0 or setting > main_job.find("ci/canary.sh"):
        findings.append("the main run does not set loglevel 1 before ci/canary.sh")
    if re.search(r"loglevel --value=0", code):
        findings.append("a workflow sets the debug loglevel 0")
    if 'entry.get("level") == 1' not in canary or "positive control failed: nextcloud.log" not in canary:
        findings.append("ci/canary.sh has no positive control of the info lines of the app")
    if any("loglevel" in text for text in php_sources):
        findings.append("the PHP app touches the loglevel")
    return findings


def _php_sources() -> list[str]:
    return [path.read_text(encoding="utf-8") for path in sorted((REPO_ROOT / "php" / "lib").rglob("*.php"))]


def _ci(name: str) -> str:
    return (REPO_ROOT / "ci" / name).read_text(encoding="utf-8")


def test_the_upgrade_job_installs_0_0_1_and_proves_the_update() -> None:
    assert upgrade_findings(deploy_source()) == []


def test_every_drift_state_runs_once_after_the_canary_and_refuses_a_start() -> None:
    assert drift_findings(deploy_source()) == []


def test_every_required_variable_of_the_drift_scripts_is_set() -> None:
    scripts = [_ci("redeploy.sh"), _ci("admin-state.sh"), _ci("lib.sh")]
    assert "INFO_XML" in required_variables(scripts[0])
    assert unset_variable_findings(deploy_source(), scripts) == []


def test_ci_runs_nextcloud_log_at_info_and_the_canary_checks_it() -> None:
    php = _php_sources()
    assert len(php) >= 20, "the scan found almost no PHP file, so it would judge nothing"
    assert loglevel_findings(deploy_source(), _ci("canary.sh"), php) == []


def test_self_the_upgrade_rules_fire() -> None:
    source = deploy_source()
    renamed = source.replace("  upgrade:\n", "  upgrade-old:\n")
    assert upgrade_findings(renamed) == ["there is not exactly one job upgrade"]
    arm_leg = (
        "          - server-version: stable35\n            php-version: '8.3'\n            runner: ubuntu-24.04-arm\n"
    )
    mutated = (
        source.replace("          path: apps/viewer\n", "          path: apps/files_pdfviewer\n")
        .replace("0|3)", "0)")
        .replace('test "${inode}" = "${STATE_DB_INODE}"', "true")
        .replace(arm_leg + "    steps:", "    steps:")
    )
    found = upgrade_findings(mutated)
    assert len(found) == 4
    assert found[0].startswith("the upgrade job runs [")
    assert found[0].endswith(" instead of 33, 34, 35 on amd64 and 35 on arm64")
    assert found[1:] == [
        "the upgrade job does not check out viewer in the branch of its server version",
        'the upgrade job lacks test "${inode}" = "${STATE_DB_INODE}"',
        "the upgrade job accepts no exit 3 of occ upgrade",
    ]
    late = "bash app-src/ci/routes.sh\n\n      - name: After the update, the old job"
    early_step = "      - name: Routes too early\n        run: bash app-src/ci/routes.sh\n\n"
    first_job_step = "      - name: A job of alice up to review at 0.0.1\n"
    swapped = source.replace(late, "true\n\n      - name: After the update, the old job").replace(
        first_job_step, early_step + first_job_step
    )
    assert "the upgrade job does not run its steps in the fixed order" in upgrade_findings(swapped)


def test_self_the_drift_rules_fire() -> None:
    source = deploy_source()
    twice = source.replace("npx playwright test --grep @missing", "npx playwright test --grep @missing --grep @drift")
    assert "@drift is called 2 times with --grep, not once" in drift_findings(twice)
    no_503 = source.replace("jq -e '.reason == \"backend_unavailable\"' app-src/ci/out/start-unreachable.json", "true")
    assert drift_findings(no_503) == ["the step of @unreachable does not check 503 backend_unavailable"]
    no_version = source.replace('PII_BACKEND_VERSION="${DRIFT_MINOR_VERSION}" ', "")
    assert drift_findings(no_version) == ["the step of @drift does not name PII_BACKEND_VERSION"]
    no_queue = source.replace('test "${status}" = "queued"', "true")
    assert drift_findings(no_queue) == ["the companion step does not read the job as queued"]
    # The canary moved behind the drift steps: right before the first "Collect
    # the logs", which is the one of the main job.
    canary_step = (
        "      - name: Canary and test file names in no database, log or copy\n        run: bash app-src/ci/canary.sh\n"
    )
    collect = "      - name: Collect the logs\n"
    early = source.replace(canary_step, "").replace(collect, canary_step + "\n" + collect, 1)
    found = drift_findings(early)
    assert "the step of @patch runs before ci/canary.sh" in found
    assert "the step of @noappapi runs before ci/canary.sh" in found
    assert "a drift step runs before ci/canary.sh" in deploy_findings(early)


def test_self_a_required_variable_left_unset_is_named() -> None:
    scripts = [_ci("redeploy.sh"), _ci("admin-state.sh"), _ci("lib.sh")]
    mutated = deploy_source().replace('echo "INFO_XML=${RUNNER_TEMP}/info-citest.xml"', "true")
    assert unset_variable_findings(mutated, scripts) == [
        "INFO_XML is required by a drift script and set nowhere in the workflow"
    ]
    sample = ': "${NC_URL:?NC_URL is required}"\n: "${OTHER:-x}"\nf() {\n\t: "${INNER:?set by the script}"\n}\n'
    assert required_variables(sample) == ["NC_URL"]


def test_self_the_loglevel_rules_fire() -> None:
    canary = _ci("canary.sh")
    mutated = deploy_source().replace("loglevel --value=1 --type=integer", "loglevel --value=0 --type=integer")
    assert loglevel_findings(
        mutated, canary.replace('entry.get("level") == 1', "True"), ["$c->setValue('loglevel', 2);"]
    ) == [
        "the main run does not set loglevel 1 before ci/canary.sh",
        "a workflow sets the debug loglevel 0",
        "ci/canary.sh has no positive control of the info lines of the app",
        "the PHP app touches the loglevel",
    ]


# -- ci/refusals.sh: the refusals on the real instance (plan 02-23) -------------------

# The four reasons the pre-check ends a job with, each on its own file.
REFUSED_FILES = (
    ("wrong_pdf_as_docx.docx", "wrong_type"),
    ("pdf_301_pages.pdf", "too_many_pages"),
    ("pdf_user_password.pdf", "encrypted_pdf"),
    ("cfb_encrypted.docx", "encrypted_document"),
)
# What the script has to say besides them, as the line that checks it.
REFUSAL_NEEDS = (
    ('[ "${got}" = "e2e_encrypted" ]', "does not check the reason e2e_encrypted of the refused start"),
    ('[ "${status}" = "confirm" ]', "does not expect the signed PDF in confirm"),
    ('awaited_event "${job_signed}" signature_notice ||', "does not ask for the event signature_notice"),
    ('grep -nx signature_confirmed <<<"${events_signed}"', "does not ask for the event signature_confirmed"),
    ('-H "requesttoken: ${token}"', "does not confirm with the request token of the session"),
    # LoginController::tryLogin refuses a form without a trusted Origin
    # (invalidOrigin) before anything else (CI run 44310663659).
    ('-H "Origin: ${origin}"', "does not send the Origin header with the login form"),
    # A session that is not logged in gets 401, a stranger 404: only 412 with
    # the words of the CSRF check proves that the missing token was the reason.
    ('[ "${code}" = "412" ]', "does not expect 412 for a confirmation without a valid request token"),
    ('[ "${got}" = "CSRF check failed" ]', "does not ask whether the CSRF check refused the confirmation"),
    (
        'csrf_refused "${job_signed}" "${CI_OUT}/refusals-confirm-no-token.json" \'without the request token\'\n',
        "does not try the confirmation without the request token",
    ),
    ('-H "requesttoken: ${made_up}"', "does not try the confirmation with a made-up request token"),
    # The positive control of the refusal: the same session confirms with its token.
    ("keep session alice", "does not hand the refused session to the confirmation"),
    ('if [ -s "${STATE}/session" ]; then', "does not confirm in the session the server refused"),
    ('[ "$(column_of oc_filecache encrypted)" = "encrypted" ]', "does not ask the database for the column encrypted"),
    ('fail "A6 does not hold', "does not stop when the column encrypted is missing"),
    ("UPDATE oc_filecache SET encrypted = 1 WHERE fileid = ${e2e_folder}", "does not set the E2E flag on the folder"),
    ('"${after_refusals}" != "${before_refusals}"', "does not compare the notifications before and after"),
    ("D-02-02 allows none", "does not judge the notifications of the refusals"),
    # The OCS API carries the rendered title in the language of the user, the
    # subject word stands in the table only (CI run 44300061301).
    (
        "SELECT subject FROM oc_notifications WHERE app = 'pii_redaction'",
        "does not read the subject word of a notification in the database",
    ),
    ('[ "${keys}" = "$3" ]', "does not compare the subject word of the database with the expected one"),
    ('[ "${shown_job}" = "1" ]', "does not ask the API whether the user sees the notification"),
    ('[ -s "${STATE}/control_passed" ]', "judges the refusals without the positive control"),
    ('[ "$((${#FAILED[@]} + ${#SKIPPED[@]}))" = "0" ]', "does not end red when a proof failed or was not run"),
)
_REFUSED_CALL = re.compile(r"^proof refused (\S+) (\S+)$", re.MULTILINE)
# A proof behind if, while or ! or before || or &&: bash switches errexit off
# inside it, and a line that fails in the proof would go unnoticed.
_PROOF_UNGUARDED = re.compile(r"^\s*(?:if|while|until|!)\s+proof\b|^\s*proof\b[^\n]*(?:\|\||&&)", re.MULTILINE)
# A message (fail, echo) that carries a request token, a password or the
# content of the cookie jar: the log of a CI run is public.
_SECRET_IN_MESSAGE = re.compile(
    r"^[^\n]*\b(?:fail|echo)\s+\"[^\n]*"
    r"(?:\$\{token\}|\$\{made_up\}|password_of|\$\{CI_PASS\}|\$\{ADMIN_PASS\}|cat \"\$\{JAR\}\")",
    re.MULTILINE,
)


def refusal_findings(script: str) -> list[str]:
    """What ci/refusals.sh has to check, read from its code lines."""
    code = _without_comments(script)
    calls = _REFUSED_CALL.findall(code)
    findings = [f"{reason} is not checked on {name}" for name, reason in REFUSED_FILES if (name, reason) not in calls]
    findings += [f"the script {what}" for needle, what in REFUSAL_NEEDS if needle not in code]
    # The count has to see a notification before it may report none.
    control = code.find("seen_notification alice")
    first = min((match.start() for match in _REFUSED_CALL.finditer(code)), default=-1)
    if control < 0 or first < 0 or control > first:
        findings.append("the script counts no notification as positive control before the refusals")
    if _PROOF_UNGUARDED.search(code):
        findings.append("the script calls a proof where errexit is switched off")
    if _SECRET_IN_MESSAGE.search(code):
        findings.append("the script prints a request token, a password or the cookie jar")
    return findings


def test_the_refusal_script_checks_every_reason_the_flag_and_the_notifications() -> None:
    assert refusal_findings(_ci("refusals.sh")) == []


def test_self_the_refusals_step_is_named_when_missing_or_late() -> None:
    source = deploy_source()
    assert source.count("ci/refusals.sh") == 1
    missing = source.replace("bash app-src/ci/refusals.sh", "true")
    assert "ci/refusals.sh is not called" in deploy_findings(missing)
    late = missing.replace(
        "bash app-src/ci/rights.sh", "bash app-src/ci/rights.sh\n          bash app-src/ci/refusals.sh"
    )
    assert deploy_findings(late) == ["the checks are not called in the fixed order"]


def test_self_the_refusal_rules_fire() -> None:
    script = _ci("refusals.sh")
    assert refusal_findings(script.replace("proof refused pdf_301_pages.pdf too_many_pages\n", "")) == [
        "too_many_pages is not checked on pdf_301_pages.pdf"
    ]
    swapped = script.replace("refused wrong_pdf_as_docx.docx wrong_type", "refused wrong_pdf_as_docx.docx damaged")
    assert refusal_findings(swapped) == ["wrong_type is not checked on wrong_pdf_as_docx.docx"]
    assert refusal_findings(script.replace('-H "requesttoken: ${token}"', "-H 'OCS-APIRequest: true'")) == [
        "the script does not confirm with the request token of the session"
    ]
    assert refusal_findings(script.replace('fail "A6 does not hold', 'echo "A6 does not hold')) == [
        "the script does not stop when the column encrypted is missing"
    ]
    assert refusal_findings(script.replace("D-02-02 allows none", "nothing to see")) == [
        "the script does not judge the notifications of the refusals"
    ]
    # A comment that names a check is no check.
    commented = script.replace(
        "proof refused cfb_encrypted.docx encrypted_document", "# proof refused cfb_encrypted.docx encrypted_document"
    )
    assert refusal_findings(commented) == ["encrypted_document is not checked on cfb_encrypted.docx"]
    no_control = script.replace("seen_notification alice", "seen_notification bob")
    assert refusal_findings(no_control) == ["the script counts no notification as positive control before the refusals"]
    # A call that is not a proof does not count: its failure would end the run
    # before the proofs after it.
    bare = script.replace("proof refused pdf_user_password.pdf", "refused pdf_user_password.pdf")
    assert refusal_findings(bare) == ["encrypted_pdf is not checked on pdf_user_password.pdf"]


def test_self_the_notification_and_proof_rules_fire() -> None:
    script = _ci("refusals.sh")
    # The fault of CI run 44300061301: the title of the API taken for the subject word.
    by_title = script.replace('[ "${keys}" = "$3" ]', '[ "${titles}" = "$3" ]')
    assert refusal_findings(by_title) == [
        "the script does not compare the subject word of the database with the expected one"
    ]
    no_table = script.replace("SELECT subject FROM oc_notifications", "SELECT 'review_ready' FROM oc_notifications")
    assert refusal_findings(no_table) == ["the script does not read the subject word of a notification in the database"]
    # The check must not turn green by asking less: the API stays a witness.
    database_only = script.replace('[ "${shown_job}" = "1" ] && ', "")
    assert refusal_findings(database_only) == ["the script does not ask the API whether the user sees the notification"]
    uncontrolled = script.replace('[ -s "${STATE}/control_passed" ]', "true")
    assert refusal_findings(uncontrolled) == ["the script judges the refusals without the positive control"]
    always_green = script.replace('[ "$((${#FAILED[@]} + ${#SKIPPED[@]}))" = "0" ]', "true")
    assert refusal_findings(always_green) == ["the script does not end red when a proof failed or was not run"]
    for unguarded in ("proof e2e_refusal || true", "if proof e2e_refusal; then :; fi", "! proof e2e_refusal"):
        assert refusal_findings(script.replace("proof e2e_refusal\n", unguarded + "\n")) == [
            "the script calls a proof where errexit is switched off"
        ]


def test_self_the_session_rules_fire() -> None:
    script = _ci("refusals.sh")
    # The fault of CI run 44310663659: the login form without the Origin header.
    assert refusal_findings(script.replace('\t\t-H "Origin: ${origin}" \\\n', "")) == [
        "the script does not send the Origin header with the login form"
    ]
    # "Anything but 2xx" passes for a session that is not logged in as well.
    lenient = script.replace('[ "${code}" = "412" ]', '[ "${code}" != "202" ]')
    assert refusal_findings(lenient) == [
        "the script does not expect 412 for a confirmation without a valid request token"
    ]
    any_reason = script.replace('[ "${got}" = "CSRF check failed" ]', "true")
    assert refusal_findings(any_reason) == ["the script does not ask whether the CSRF check refused the confirmation"]
    no_bare = script.replace(
        'csrf_refused "${job_signed}" "${CI_OUT}/refusals-confirm-no-token.json" \'without the request token\'\n', ""
    )
    assert refusal_findings(no_bare) == ["the script does not try the confirmation without the request token"]
    no_made_up = script.replace(' \\\n\t\t-H "requesttoken: ${made_up}"', "")
    assert refusal_findings(no_made_up) == ["the script does not try the confirmation with a made-up request token"]
    # Without the hand-over the confirmation logs in again: no control of the refusal.
    assert refusal_findings(script.replace("keep session alice\n", "")) == [
        "the script does not hand the refused session to the confirmation"
    ]
    always_new = script.replace('if [ -s "${STATE}/session" ]; then', "if false; then")
    assert refusal_findings(always_new) == ["the script does not confirm in the session the server refused"]
    for leak in (
        '\tfail "the token is ${token}"\n',
        '\techo "tried $(password_of alice)"\n',
        '\techo "cookies: $(cat "${JAR}")"\n',
    ):
        leaking = script.replace("\tkeep session alice\n", "\tkeep session alice\n" + leak)
        assert refusal_findings(leaking) == ["the script prints a request token, a password or the cookie jar"]


# -- sandbox.yml: the container proofs of phase 2 (plan 02-12) -------------------------

SANDBOX = WORKFLOWS / "sandbox.yml"
SANDBOX_NEEDS = (
    "target: test",
    "push: false",
    "load: true",
    "--network none",
    "docker exec",
    "-m container",
    "tcpdump -i docker0",
    "--dns 192.0.2.1",
    "uses: actions/cache@",
    "permissions:\n  contents: read",
    # The container has no ci/: the corpus comes from the runner (plan 02-21).
    "python3 ci/make_corpus.py",
    '-v "${CORPUS}:/corpus:ro"',
    "-e PII_CORPUS=/corpus",
    # The layer sizes of the test stage, in the same run as IMAGE-SIZE: only a
    # layer of this build may be called a growth (plan 02-35, L-02-13).
    "docker image history",
    "IMAGE-LAYER",
    # The index fixtures of phase 3 come from the runner like the corpus (plan 03-14).
    "make_index_fixtures",
    "PII_INDEX_FIXTURES",
)
_TOLERANCE = (
    "|| true",
    "continue-on-error",
    "-eq 5",
    "exit 5",
    "== 5",
    "--suppress-no-test-exit-code",
)


def sandbox_problems(source: str) -> list[str]:
    """What sandbox.yml misses or must never carry."""
    found = [f"missing {needle!r}" for needle in SANDBOX_NEEDS if needle not in source]
    if "push: true" in source:
        found.append("pushes the test stage")
    if "secrets." in source:
        found.append("names a secret")
    return found


def tolerance_problems(source: str) -> list[str]:
    """Every way an empty or failing container run could pass."""
    found = [f"tolerates with {pattern!r}" for pattern in _TOLERANCE if pattern in source]
    for line in source.splitlines():
        if "docker exec" in line and "pytest" in line and "PII_IN_CONTAINER=1" not in line:
            found.append(f"pytest without PII_IN_CONTAINER=1: {line.strip()[:60]}")
    for needle in ("test -f /app/tests/test_lo_network.py", "test_container_smoke.py", "::notice::bridge test absent"):
        if needle not in source:
            found.append(f"bridge step misses {needle!r}")
    return found


def test_sandbox_workflow_rules() -> None:
    assert sandbox_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_sandbox_workflow_never_tolerates_empty_runs() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    assert tolerance_problems(source) == []
    assert source.count("tcpdump -i docker0") == 1
    assert source.count("test -f /app/tests/test_lo_network.py") == 1


def test_self_the_sandbox_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    assert "missing '--network none'" in sandbox_problems(source.replace("--network none", "--network bridge"))
    assert "pushes the test stage" in sandbox_problems(source.replace("push: false", "push: true"))
    assert "names a secret" in sandbox_problems(source + "\n# ${{ secrets.TOKEN }}\n")


# The step of plan 02-35 and the step right after it, so the self test below can cut it out.
LAYER_STEP = "      - name: Log the layer sizes of the test stage"
STEP_AFTER_LAYERS = "      - name: Restore the models"


def test_the_layer_step_asks_for_byte_counts() -> None:
    """Without --human=false docker prints "107MB" and the number check of the step would never fire."""
    source = SANDBOX.read_text(encoding="utf-8")
    step = source.partition(LAYER_STEP)[2].partition(STEP_AFTER_LAYERS)[0]
    assert "--human=false" in step
    assert "pii-sandbox:test" in step
    # The size check and the empty-output check both end the step.
    assert step.count("exit 1") == 2


def test_self_the_sandbox_rules_fire_without_the_layer_step() -> None:
    """A source without the whole step, not just without the word: the gate has to notice it is gone."""
    source = SANDBOX.read_text(encoding="utf-8")
    head, _, rest = source.partition(LAYER_STEP)
    without = head + STEP_AFTER_LAYERS + rest.partition(STEP_AFTER_LAYERS)[2]

    assert LAYER_STEP not in without
    assert sorted(sandbox_problems(without)) == ["missing 'IMAGE-LAYER'", "missing 'docker image history'"]


# -- sandbox.yml: the index fixtures of phase 3 (plan 03-14) ---------------------------------

INDEX_STEP = "      - name: Make the index fixtures"
SERVER_STEP = "      - name: Start the server as PID 1 without a network"
INDEX_MAKE = "pii-sandbox:test -I /ci/make_index_fixtures.py /out"
INDEX_CI_MOUNT = '-v "${GITHUB_WORKSPACE}/ci:/ci:ro"'
INDEX_MOUNT = '-v "${INDEX_FIXTURES}:/index-fixtures:ro"'
INDEX_ENV = "-e PII_INDEX_FIXTURES=/index-fixtures"


def index_fixture_problems(source: str) -> list[str]:
    """The fixtures of ci/make_index_fixtures.py: made in the test image before the server starts, mounted read only."""
    found: list[str] = []
    if INDEX_STEP not in source:
        return ["no step makes the index fixtures"]
    step = source.partition(INDEX_STEP)[2].partition("\n      - name: ")[0]
    if INDEX_MAKE not in step:
        found.append("the step does not run make_index_fixtures.py in the test image")
    if INDEX_CI_MOUNT not in step:
        found.append("ci/ is not mounted read only into the fixture run")
    if "--network none" not in step:
        found.append("the fixture run has a network")
    if source.index(INDEX_STEP) > source.index(SERVER_STEP):
        found.append("the fixtures are made after the server started")
    server = source.partition(SERVER_STEP)[2].partition("\n      - name: ")[0]
    if INDEX_MOUNT not in server:
        found.append("sbx does not mount the index fixtures read only")
    runs = [line for line in source.splitlines() if "docker exec" in line and "/app/tests\n" in line + "\n"]
    if not runs or any(INDEX_ENV not in line for line in runs):
        found.append("the container run does not name PII_INDEX_FIXTURES")
    return found


def test_the_index_fixtures_are_made_and_mounted() -> None:
    assert index_fixture_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_index_fixture_rules_fire_without_the_step() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    head, _, rest = source.partition(INDEX_STEP)
    without = head + "      - name: " + rest.partition("\n      - name: ")[2]
    assert INDEX_STEP not in without
    assert index_fixture_problems(without) == ["no step makes the index fixtures"]
    assert "missing 'make_index_fixtures'" in sandbox_problems(without)


def test_self_the_index_fixture_rules_fire_on_each_part() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    writable = source.replace(INDEX_CI_MOUNT, '-v "${GITHUB_WORKSPACE}/ci:/ci"')
    assert index_fixture_problems(writable) == ["ci/ is not mounted read only into the fixture run"]
    unmounted = source.replace(INDEX_MOUNT, "")
    assert index_fixture_problems(unmounted) == ["sbx does not mount the index fixtures read only"]
    unnamed = source.replace(INDEX_ENV + " ", "")
    assert index_fixture_problems(unnamed) == ["the container run does not name PII_INDEX_FIXTURES"]
    head, step, rest = source.partition(INDEX_STEP)
    body, sep, tail = rest.partition("\n      - name: ")
    networked = head + step + body.replace("--network none", "--network bridge") + sep + tail
    assert index_fixture_problems(networked) == ["the fixture run has a network"]
    collect = "      - name: Collect the measurements"
    removed = head + sep.lstrip("\n") + tail
    moved = removed.replace(collect, step + body + "\n" + collect, 1)
    assert index_fixture_problems(moved) == ["the fixtures are made after the server started"]


CORPUS_MOUNT = '-v "${CORPUS}:/corpus:ro"'


def bridge_corpus_problems(source: str) -> list[str]:
    """The network proof of plan 02-22 reads the corpus in both containers: mounted twice, named on the bridge run."""
    found: list[str] = []
    if source.count(CORPUS_MOUNT) != 2:
        found.append("the corpus is not mounted into both containers")
    bridge = [line for line in source.splitlines() if "pytest" in line and "test_lo_network.py" in line]
    if not bridge or any("-e PII_CORPUS=/corpus" not in line for line in bridge):
        found.append("the bridge run of test_lo_network.py does not name PII_CORPUS")
    return found


def test_both_containers_get_the_corpus() -> None:
    assert bridge_corpus_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_bridge_corpus_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    one_mount = source.replace(f"            {CORPUS_MOUNT} \\\n", "", 1)
    assert "the corpus is not mounted into both containers" in bridge_corpus_problems(one_mount)
    unnamed = source.replace("-e PII_CORPUS=/corpus sbx-bridge", "sbx-bridge")
    assert bridge_corpus_problems(unnamed) == ["the bridge run of test_lo_network.py does not name PII_CORPUS"]


def test_self_the_tolerance_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    run = "-m container /app/tests\n"
    assert run in source
    assert "tolerates with '|| true'" in tolerance_problems(source.replace(run, "-m container /app/tests || true\n"))
    assert "tolerates with '-eq 5'" in tolerance_problems(source + '\n[ "$?" -eq 5 ]\n')
    assert "tolerates with 'continue-on-error'" in tolerance_problems(source + "\n    continue-on-error: true\n")
    bare = source.replace("docker exec -e PII_IN_CONTAINER=1 -e PII_MODELS", "docker exec -e PII_MODELS")
    assert any("without PII_IN_CONTAINER" in problem for problem in tolerance_problems(bare))
    notice = "bridge step misses '::notice::bridge test absent'"
    assert notice in tolerance_problems(source.replace("::notice::bridge", "bridge"))


# -- sandbox.yml: the real corpus of plan 02-24 (owner 28.11.2026) -------------------------

REAL_FETCH = "python3 ci/fetch_corpus.py ci/out/real-corpus"
REAL_CONVERT = "pii-sandbox:test -I /opt/convert_corpus.py /real-corpus /real-derived"
REAL_MOUNTS = '-v "${REAL_CORPUS}:/real-corpus:ro" -v "${REAL_DERIVED}:/real-derived:ro"'
REAL_ENV = "-e PII_REAL_CORPUS=/real-corpus -e PII_REAL_DERIVED=/real-derived"
REAL_CAP = 'python3 ci/soffice_cap.py --arch "${ARCH}" "${RUNNER_TEMP}/measurements/measurements.json"'


def _steps(source: str) -> list[str]:
    """The text of every step of the jobs, split at its "- name:" line."""
    return re.split(r"(?m)^ {6}- name: ", source)[1:]


def real_corpus_problems(source: str) -> list[str]:
    """Fetched on every run, converted without network, mounted read only, named to the tests, never uploaded."""
    found: list[str] = []
    steps = _steps(source)
    fetch = [step for step in steps if REAL_FETCH in step]
    if len(fetch) != 1:
        found.append("the real corpus is not fetched exactly once")
    elif re.search(r"(?m)^ {8}if:", fetch[0]):
        found.append("the fetch of the real corpus is skipped on a cache hit, so the cache is never hashed again")
    convert = [step for step in steps if REAL_CONVERT in step]
    if len(convert) != 1 or "docker run --rm --network none" not in convert[0]:
        found.append("the PDFs are not converted in a container without network")
    if source.count(REAL_MOUNTS) != 1:
        found.append("the real corpus is not mounted read only into the server container")
    runs = [line for line in source.splitlines() if "docker exec" in line and line.endswith("-m container /app/tests")]
    if not runs or any(REAL_ENV not in line for line in runs):
        found.append("the container tests are not told where the real corpus is")
    for step in steps:
        if "actions/upload-artifact@" in step and "real" in step:
            found.append("an artifact names the real corpus")
    cap = [step for step in steps if REAL_CAP in step]
    if len(cap) != 1 or re.search(r"(?m)^ {8}if:", cap[0]):
        found.append("the cap of the architecture is not derived after the measurement")
    order = [source.find(needle) for needle in (REAL_FETCH, REAL_CONVERT, REAL_MOUNTS, REAL_ENV, REAL_CAP)]
    if -1 not in order and order != sorted(order):
        found.append("the real corpus steps run out of order")
    return found


def test_the_real_corpus_reaches_the_measurement_and_never_leaves_the_runner() -> None:
    assert real_corpus_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_real_corpus_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    skipped = source.replace(
        f"        run: |\n          {REAL_FETCH}",
        f"        if: steps.real.outputs.cache-hit != 'true'\n        run: |\n          {REAL_FETCH}",
    )
    assert real_corpus_problems(skipped) == [
        "the fetch of the real corpus is skipped on a cache hit, so the cache is never hashed again"
    ]
    online = source.replace("docker run --rm --network none --user", "docker run --rm --user")
    assert real_corpus_problems(online) == ["the PDFs are not converted in a container without network"]
    writable = source.replace(
        '"${REAL_CORPUS}:/real-corpus:ro" -v "${REAL_DERIVED}:/real-derived:ro"',
        '"${REAL_CORPUS}:/real-corpus" -v "${REAL_DERIVED}:/real-derived:ro"',
    )
    assert real_corpus_problems(writable) == ["the real corpus is not mounted read only into the server container"]
    unnamed = source.replace(f" {REAL_ENV} sbx", " sbx")
    assert real_corpus_problems(unnamed) == ["the container tests are not told where the real corpus is"]
    uploaded = source.replace("path: ${{ runner.temp }}/measurements/", "path: ${{ runner.temp }}/real-derived/")
    assert real_corpus_problems(uploaded) == ["an artifact names the real corpus"]
    no_cap = source.replace(REAL_CAP, "true")
    assert real_corpus_problems(no_cap) == ["the cap of the architecture is not derived after the measurement"]
    assert real_corpus_problems(source.replace(REAL_FETCH, "true")) == ["the real corpus is not fetched exactly once"]


# -- sandbox.yml: the conversion cache of plan 03-17 (owner 17.12.2026) ----------------------

CONVERT_CACHE_KEY = "real-derived-${{ matrix.arch }}-${{ steps.convfp.outputs.key }}"
CONVERT_CHECK = "pii-sandbox:test -I /opt/convert_corpus.py --check /real-corpus /real-derived"
CONVERT_CACHE_LINE = 'line="CORPUS-CONVERT-CACHE arch=${ARCH} result=${result} save=${save} key=${CONVERT_KEY}"'
CONVERT_SAVE_GATE = "if: steps.convert.outputs.save == 'true'"
CONVERT_SOURCES = "sha256sum ./*.pdf manifest.json"
CONVERT_CONVERTER = "dpkg-query"


def convert_cache_problems(source: str) -> list[str]:
    """A hit counts only when the sources and the converter match, it is visible, and it can be turned off."""
    found: list[str] = []
    steps = _steps(source)
    if source.count(CONVERT_CACHE_KEY) != 2:
        found.append("the restore and the save of the converted corpus do not use one and the same key")
    fingerprint = [step for step in steps if "CORPUS-CONVERT-KEY" in step]
    if len(fingerprint) != 1:
        found.append("the key of the converted corpus is not made in exactly one step")
    else:
        if CONVERT_SOURCES not in fingerprint[0]:
            found.append("the key does not hash the source files of the corpus")
        if CONVERT_CONVERTER not in fingerprint[0]:
            found.append("the key does not hash the converter of the test image")
    if CONVERT_CHECK not in source:
        found.append("a restored folder is taken without checking it against the corpus")
    if CONVERT_CACHE_LINE not in source:
        found.append("the log does not say whether the corpus was converted or restored")
    if "fresh_convert" not in source or "schedule:" not in source:
        found.append("there is no regular run that converts without the cache")
    if CONVERT_SAVE_GATE not in source:
        found.append("the cache is saved without the gate of the conversion step")
    return found


def test_the_conversion_cache_cannot_hide_a_stale_folder() -> None:
    assert convert_cache_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_conversion_cache_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    other_key = source.replace(
        f"          key: {CONVERT_CACHE_KEY}\n",
        "          key: real-derived-${{ matrix.arch }}\n",
        1,
    )
    assert convert_cache_problems(other_key) == [
        "the restore and the save of the converted corpus do not use one and the same key"
    ]
    assert convert_cache_problems(source.replace(CONVERT_SOURCES, "true")) == [
        "the key does not hash the source files of the corpus"
    ]
    assert convert_cache_problems(source.replace(CONVERT_CONVERTER, "true")) == [
        "the key does not hash the converter of the test image"
    ]
    assert convert_cache_problems(source.replace(CONVERT_CHECK, "true")) == [
        "a restored folder is taken without checking it against the corpus"
    ]
    assert convert_cache_problems(source.replace(CONVERT_CACHE_LINE, 'line="done"')) == [
        "the log does not say whether the corpus was converted or restored"
    ]
    assert convert_cache_problems(source.replace("  schedule:\n", "")) == [
        "there is no regular run that converts without the cache"
    ]
    assert convert_cache_problems(source.replace(CONVERT_SAVE_GATE, "if: always()")) == [
        "the cache is saved without the gate of the conversion step"
    ]


def test_the_container_job_may_run_longer_than_the_run_that_was_cut_off() -> None:
    """Plan 03-17: run 49964376278 ended the arm64 job at 2:00:48 on the old limit of 120 min."""
    assert "    timeout-minutes: 150\n" in SANDBOX.read_text(encoding="utf-8")


def test_the_conversions_run_three_at_once() -> None:
    """The measured 38,9 min of arm64 are six conversions one after another; nothing is left out."""
    source = SANDBOX.read_text(encoding="utf-8")
    assert "-e PII_CONVERT_WORKERS=3" in source


# -- sandbox.yml: the soffice diagnosis of quick 261128-qaa (owner 28.11.2026) ---------------

REAL_DIAG_RUN = "pii-sandbox:test -I /opt/soffice_diag.py /real-derived /real-diag"
REAL_DIAG_MOUNT = '-v "${REAL_DIAG}:/real-diag:ro"'
REAL_DIAG_ENV = "-e PII_REAL_DIAG=/real-diag"
REAL_DIAG_DERIVED = '-v "${REAL_DERIVED}:/real-derived:ro"'
REAL_DIAG_STEP = "      - name: Inventory the images of the derived files and make the tiny copies\n"


def real_diag_problems(source: str) -> list[str]:
    """Inventory on every run without network, the diag folder read only in the server container and named."""
    found: list[str] = []
    steps = _steps(source)
    diag = [step for step in steps if REAL_DIAG_RUN in step]
    if len(diag) != 1 or "docker run --rm --network none" not in diag[0] or REAL_DIAG_DERIVED not in diag[0]:
        found.append("the inventory does not run exactly once in a container without network")
    elif re.search(r"(?m)^ {8}if:", diag[0]):
        found.append("the inventory step is skipped on some runs")
    if source.count(REAL_DIAG_MOUNT) != 1:
        found.append("the diag folder is not mounted read only into the server container")
    runs = [line for line in source.splitlines() if "docker exec" in line and line.endswith("-m container /app/tests")]
    if not runs or any(f"{REAL_DIAG_ENV} {REAL_ENV}" not in line for line in runs):
        found.append("the container tests are not told where the diag folder is")
    order = [source.find(needle) for needle in (REAL_CONVERT, REAL_DIAG_RUN, REAL_DIAG_MOUNT, REAL_DIAG_ENV)]
    if -1 not in order and order != sorted(order):
        found.append("the diag steps run out of order")
    return found


def test_the_diag_folder_is_made_without_network_and_mounted_read_only() -> None:
    assert real_diag_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_diag_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    run = "docker run --rm --network none --user 10001:10001 --entrypoint /app/.venv/bin/python \\\n"
    online_step = f"{run}            {REAL_DIAG_DERIVED}"
    assert source.count(online_step) == 1
    online = source.replace(online_step, online_step.replace("--network none ", ""))
    assert real_diag_problems(online) == ["the inventory does not run exactly once in a container without network"]
    assert source.count(REAL_DIAG_STEP) == 1
    skipped = source.replace(REAL_DIAG_STEP, f"{REAL_DIAG_STEP}        if: matrix.arch == 'amd64'\n")
    assert real_diag_problems(skipped) == ["the inventory step is skipped on some runs"]
    writable = source.replace(REAL_DIAG_MOUNT, '-v "${REAL_DIAG}:/real-diag"')
    assert real_diag_problems(writable) == ["the diag folder is not mounted read only into the server container"]
    unnamed = source.replace(f"{REAL_DIAG_ENV} ", "")
    assert real_diag_problems(unnamed) == ["the container tests are not told where the diag folder is"]
    missing = source.replace(REAL_DIAG_RUN, "true")
    assert real_diag_problems(missing) == ["the inventory does not run exactly once in a container without network"]
    early = source.replace(REAL_DIAG_RUN, "true").replace(REAL_FETCH, f"{REAL_FETCH}\n          # {REAL_DIAG_RUN}")
    assert "the diag steps run out of order" in real_diag_problems(early)


# -- sandbox.yml: the image size of the test stage (plan 02-24, quick 261129-j0a) ---------

IMAGE_SIZE_NAME = "Log the test stage image size"
IMAGE_SIZE_BUILD = "Build the test stage locally"
IMAGE_SIZE_INSPECT = "docker image inspect --format '{{.Size}}' pii-sandbox:test"
IMAGE_SIZE_LINE = "IMAGE-SIZE stage=test arch=${ARCH} bytes=${bytes} mib=${mib}"
IMAGE_SIZE_ARCH = "ARCH: ${{ matrix.arch }}"
IMAGE_SIZE_NUMERIC = "''|*[!0-9]*)"
IMAGE_SIZE_POSITIVE = 'test "${bytes}" -gt 0'
IMAGE_SIZE_SUMMARY = 'echo "${line}" >> "${GITHUB_STEP_SUMMARY}"'


def image_size_problems(source: str) -> list[str]:
    """One step right after the build: the size of pii-sandbox:test, checked and logged as one IMAGE-SIZE line."""
    found: list[str] = []
    steps = _steps(source)
    named = [index for index, step in enumerate(steps) if step.startswith(f"{IMAGE_SIZE_NAME}\n")]
    if len(named) != 1:
        return ["the image size step is not there exactly once"]
    index = named[0]
    step = steps[index]
    if index == 0 or not steps[index - 1].startswith(f"{IMAGE_SIZE_BUILD}\n"):
        found.append("the image size step does not follow the build of the test stage")
    if re.search(r"(?m)^ {8}if:", step):
        found.append("the image size step is skipped on some runs")
    if IMAGE_SIZE_INSPECT not in step:
        found.append("the image size step does not inspect pii-sandbox:test")
    if "set -euo pipefail" not in step:
        found.append("the image size step does not stop on a failing command")
    if IMAGE_SIZE_NUMERIC not in step or IMAGE_SIZE_POSITIVE not in step:
        found.append("the image size step accepts a size that is not a positive integer")
    if IMAGE_SIZE_ARCH not in step or IMAGE_SIZE_LINE not in step:
        found.append("the image size step does not log the IMAGE-SIZE line with the architecture")
    if IMAGE_SIZE_SUMMARY not in step:
        found.append("the image size step does not write the step summary")
    return found


def test_the_test_stage_image_size_is_logged_after_the_build() -> None:
    assert image_size_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_image_size_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    heading = f"      - name: {IMAGE_SIZE_NAME}\n"
    assert source.count(heading) == 1
    assert image_size_problems(source.replace(heading, "      - name: Something else\n")) == [
        "the image size step is not there exactly once"
    ]
    build = f"      - name: {IMAGE_SIZE_BUILD}\n"
    assert image_size_problems(source.replace(build, "      - name: Build it\n")) == [
        "the image size step does not follow the build of the test stage"
    ]
    skipped = source.replace(heading, f"{heading}        if: matrix.arch == 'amd64'\n")
    assert image_size_problems(skipped) == ["the image size step is skipped on some runs"]
    other = source.replace(IMAGE_SIZE_INSPECT, "docker image inspect --format '{{.Size}}' python:3.13")
    assert image_size_problems(other) == ["the image size step does not inspect pii-sandbox:test"]
    loose = source.replace("          set -euo pipefail\n          bytes=", "          bytes=")
    assert image_size_problems(loose) == ["the image size step does not stop on a failing command"]
    for weakened in (IMAGE_SIZE_NUMERIC, IMAGE_SIZE_POSITIVE):
        assert image_size_problems(source.replace(weakened, "true")) == [
            "the image size step accepts a size that is not a positive integer"
        ]
    no_arch = source.replace(IMAGE_SIZE_LINE, "IMAGE-SIZE stage=test bytes=${bytes} mib=${mib}")
    assert image_size_problems(no_arch) == [
        "the image size step does not log the IMAGE-SIZE line with the architecture"
    ]
    assert image_size_problems(source.replace(IMAGE_SIZE_SUMMARY, 'echo "${line}"')) == [
        "the image size step does not write the step summary"
    ]


# -- sandbox.yml: the canaries of a run (plan 02-37, L-02-15) ----------------------------

CANARY_STEP = "Make the canaries for this run"
CANARY_NAMES = ("CANARY_SECRET", "CANARY_HP", "CANARY_KEY")
CANARY_RANDOM = "openssl rand -hex 16"
# A value derived from the run is known without a leak: the finding of AR-02-15.
GITHUB_CONTEXT = ("github.run_id", "github.sha", "github.ref", "github.run_number", "github.run_attempt")
PRINTERS = ("echo", "printf", "cat")
# Where a canary value may go: the masking call, the environment file of the job and a file.
VALUE_SINKS = ('>> "${GITHUB_ENV}"', "> /dev/null")


def _first_container(source: str) -> int:
    """Where the first container really starts; a comment that names docker run is no start."""
    offset = 0
    for line in source.splitlines(keepends=True):
        if line.strip().startswith("docker run"):
            return offset
        offset += len(line)
    return -1


def canary_problems(source: str) -> list[str]:
    """The canaries of a run: random, masked, never printed, and made before the first container."""
    found: list[str] = []
    for line in source.splitlines():
        if "CANARY" in line and any(needle in line for needle in GITHUB_CONTEXT):
            found.append(f"a canary comes from the context of the run: {line.strip()[:60]}")
    steps = [step for step in _steps(source) if step.startswith(f"{CANARY_STEP}\n")]
    if len(steps) != 1:
        found.append("the canaries are not made in exactly one step")
    else:
        step = steps[0]
        if step.count(CANARY_RANDOM) != len(CANARY_NAMES):
            found.append("the canaries are not made at random, one draw each")
        if "set -euo pipefail" not in step:
            found.append("the step that makes the canaries does not stop on a failing command")
        for name in CANARY_NAMES:
            if f'echo "::add-mask::${{{name}}}"' not in step:
                found.append(f"{name} is not masked for the log")
            if f'echo "{name}=${{{name}}}" >> "${{GITHUB_ENV}}"' not in step:
                found.append(f"{name} is not handed on through the environment file")
    for line in source.splitlines():
        text = line.strip()
        if "${CANARY" not in text or not any(text.startswith(word) for word in PRINTERS):
            continue
        if "::add-mask::" in text or any(sink in text for sink in VALUE_SINKS):
            continue
        found.append(f"a step prints a canary value: {text[:60]}")
    made, first_container = source.find(f"- name: {CANARY_STEP}"), _first_container(source)
    if made == -1 or (first_container != -1 and made > first_container):
        found.append("the canaries are made after the first container starts")
    return found


def test_the_canaries_are_random_and_masked() -> None:
    source = SANDBOX.read_text(encoding="utf-8")

    assert canary_problems(source) == []
    # Every container still gets all three, and the key still reaches the certificate folder.
    for name in CANARY_NAMES:
        assert f'"${{{name}}}"' in source, name


def test_self_the_canary_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    derived = source.replace(f'CANARY_SECRET="$({CANARY_RANDOM})"', "CANARY_SECRET=canary-app-${{ github.run_id }}")
    assert any("comes from the context of the run" in problem for problem in canary_problems(derived))
    assert "the canaries are not made at random, one draw each" in canary_problems(
        source.replace(f'CANARY_HP="$({CANARY_RANDOM})"', 'CANARY_HP="canary-hp-fixed"')
    )
    assert "CANARY_KEY is not masked for the log" in canary_problems(
        source.replace('echo "::add-mask::${CANARY_KEY}"\n          ', "")
    )
    assert "CANARY_HP is not handed on through the environment file" in canary_problems(
        source.replace('echo "CANARY_HP=${CANARY_HP}" >> "${GITHUB_ENV}"\n          ', "")
    )
    loose = source.replace(f'          set -euo pipefail\n          CANARY_SECRET="$({CANARY_RANDOM})"', "")
    assert "the step that makes the canaries does not stop on a failing command" in canary_problems(loose)
    printed = source.replace(
        '          echo "::add-mask::${CANARY_SECRET}"\n',
        '          echo "the secret is ${CANARY_SECRET}"\n',
    )
    assert any("prints a canary value" in problem for problem in canary_problems(printed))
    # The line that writes the key into the certificate folder stays allowed: it ends in a file.
    assert "printf '%s\\n' \"${CANARY_KEY}\" | sudo tee" in source
    heading = f"      - name: {CANARY_STEP}\n"
    assert canary_problems(source.replace(heading, "      - name: Something else\n")) == [
        "the canaries are not made in exactly one step",
        "the canaries are made after the first container starts",
    ]
    late = source.replace(heading, "").replace("      - name: Collect the measurements\n", heading)
    assert "the canaries are made after the first container starts" in canary_problems(late)


# -- sandbox.yml: the memory flood of plan 02-28 (L-02-12, AR-02-12) ----------------------

MEM_CONTAINER = "--name sbx-mem"
MEM_LIMIT = "--memory=1024m"
MEM_SWAP = "--memory-swap=1024m"
MEM_ENV = "-e PII_MEM_CAP_MIB="
MEM_SELECT = "-k memflood"
MEM_EXCLUDE = '-k "not memflood"'
MEM_START_STEP = "Start a memory capped container"
MEM_MEASURE_STEP = "Measure a memory flood in the detect jail"
MEM_OUTSIDE_STEP = "Who was killed in the memory capped container"
SERVER_STEP = "Start the server as PID 1 without a network"


def memory_cap_problems(source: str) -> list[str]:
    """The flood runs in a container with a cgroup memory limit, and nowhere else.

    The protection of the suite does not come from a small flood: it comes from
    the limit hanging on a container of its own, from the selection by name
    here, and from the exclusion in the run of sbx, which has no limit at all.
    """
    found: list[str] = []
    steps = _steps(source)
    start = [step for step in steps if step.startswith(f"{MEM_START_STEP}\n")]
    if len(start) != 1 or any(needle not in start[0] for needle in (MEM_CONTAINER, MEM_LIMIT, MEM_SWAP)):
        found.append("the memory capped container is not started with a cgroup memory limit")
    measure = [step for step in steps if step.startswith(f"{MEM_MEASURE_STEP}\n")]
    if len(measure) != 1 or MEM_ENV not in measure[0] or MEM_SELECT not in measure[0]:
        found.append("the flood is not measured in the capped container")
    main_run = [
        line for line in source.splitlines() if "docker exec" in line and line.endswith("-m container /app/tests")
    ]
    if not main_run or any(MEM_EXCLUDE not in line for line in main_run):
        found.append("the run of the whole suite does not exclude the flood")
    # Without the comments: _steps hands the comment lines of the next step to
    # this one, and the comment there explains why sbx carries no memory limit.
    server = [_without_comments(step) for step in steps if step.startswith(f"{SERVER_STEP}\n")]
    if len(server) != 1 or "--memory" in server[0]:
        found.append("the server container of the suite carries a memory limit of its own")
    if source.count(MEM_SELECT) != 1 or source.count(MEM_EXCLUDE) != 1:
        found.append("the flood is selected or excluded more than once")
    return found


def test_the_memory_flood_only_runs_in_the_capped_container() -> None:
    assert memory_cap_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_memory_cap_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    uncapped = source.replace(f" {MEM_LIMIT} {MEM_SWAP}", "")
    assert memory_cap_problems(uncapped) == ["the memory capped container is not started with a cgroup memory limit"]
    unnamed = source.replace(f" {MEM_ENV}1024", "")
    assert memory_cap_problems(unnamed) == ["the flood is not measured in the capped container"]
    everywhere = source.replace(f" {MEM_EXCLUDE}", "")
    assert memory_cap_problems(everywhere) == [
        "the run of the whole suite does not exclude the flood",
        "the flood is selected or excluded more than once",
    ]
    capped_suite = source.replace(
        "          docker run -d --name sbx --network none \\\n",
        "          docker run -d --name sbx --network none --memory=4096m \\\n",
    )
    assert memory_cap_problems(capped_suite) == ["the server container of the suite carries a memory limit of its own"]
    twice = source.replace(
        "        run: |\n          set -o pipefail\n",
        f"        run: |\n          # {MEM_SELECT}\n          set -o pipefail\n",
    )
    assert memory_cap_problems(twice) == ["the flood is selected or excluded more than once"]


OUTSIDE_FIELDS = (".State.OOMKilled", ".State.Running", ".State.ExitCode")
OUTSIDE_WORDS = ("killed=child", "killed=server", "killed=none", "killed=before_flood", "killed=other")
OUTSIDE_LINE = "L-02-12 killed="
OUTSIDE_FILE = "l_02_12_outside.json"
OUTSIDE_COPY = "docker cp sbx-mem:/app/tests/out/measurements.json"
OUTSIDE_ANY_CHILD = 'grep -q "killed=child"'
OUTSIDE_LAST_LINE = '"${RUNNER_TEMP}/memflood.log" | tail -n 1 ||'
OOM_GATE_STEP = "Kernel OOM records of the memory flood"
OOM_GATE_CALL = 'python3 -I ci/oom_records.py "${id}"'
MEM_TEE = 'tee "${RUNNER_TEMP}/memflood.log"'
MEM_PIPEFAIL = "set -o pipefail"


def _branches(step: str) -> list[str]:
    """The if/elif lines of a shell step, comments left out.

    The verdict of the outside step may rest on Running and on nothing else.
    Docker sets State.OOMKilled as soon as any process in the cgroup is taken,
    the child included, which is the very case this measurement provokes; run
    49216834798 reported oom_killed=true next to running=true and a heartbeat
    that answered. A branch that reads OOMKilled therefore calls every correct
    measurement killed=server. Looked for in the branches, not in the whole
    step, because the field stays in the printed line and in the file as
    evidence that an OOM event happened.
    """
    return [
        line.strip()
        for line in step.splitlines()
        if line.strip().startswith(("if [", "elif [")) and not line.strip().startswith("#")
    ]


def outside_watch_problems(source: str) -> list[str]:
    """The only evidence that can survive the death of the container: read from the runner, after the measurement.

    Inside the capped container nothing can be written once its server (PID 1)
    is gone; tests/out dies with it. So the transcript has to be teed onto the
    runner while the flood runs (and pipefail has to keep a failing test a
    failing step), and the state of the container has to be read from outside
    with if: always(). Without the docker cp the keys l_02_12_* of sbx-mem never
    reach the artifact, because "Collect the measurements" only copies out of sbx.
    """
    found: list[str] = []
    steps = _steps(source)
    measure = [step for step in steps if step.startswith(f"{MEM_MEASURE_STEP}\n")]
    if len(measure) != 1 or MEM_PIPEFAIL not in measure[0] or MEM_TEE not in measure[0]:
        found.append("the measuring step does not tee its output onto the runner under pipefail")
    outside = [step for step in steps if step.startswith(f"{MEM_OUTSIDE_STEP}\n")]
    if len(outside) != 1:
        return [*found, "the step that reads the container from outside is not there exactly once"]
    step = outside[0]
    if not re.search(r"(?m)^ {8}if: always\(\)", step):
        found.append("the outside step does not run on every end of the measurement")
    if "docker inspect sbx-mem" not in step or any(field not in step for field in OUTSIDE_FIELDS):
        found.append("the outside step does not read OOMKilled, Running and ExitCode of the container")
    if "docker logs --tail" not in step:
        found.append("the outside step does not read the log of the container")
    if OUTSIDE_LINE not in step:
        found.append("the outside step writes no L-02-12 killed= line")
    if any(word not in step for word in OUTSIDE_WORDS):
        found.append("the outside step cannot name all five ends")
    if OUTSIDE_FILE not in step:
        found.append("the outside step leaves no measurement file on the runner")
    if OUTSIDE_COPY not in step:
        found.append("the measurements of the capped container are never copied out of it")
    if any("oom_killed" in branch for branch in _branches(step)):
        found.append("the outside step decides who was killed from OOMKilled")
    # Plan 02-41, run 49474961060: a killed=child anywhere in the log said
    # child although pytest died in a later flood. Only the last line counts.
    if OUTSIDE_ANY_CHILD in step or OUTSIDE_LAST_LINE not in step:
        found.append("the outside step takes killed=child from any line instead of the last flood line")
    if source.find(f"- name: {MEM_MEASURE_STEP}") > source.find(f"- name: {MEM_OUTSIDE_STEP}"):
        found.append("the outside step runs before the measurement")
    return found


def test_the_outside_view_of_the_flood_is_read_from_the_runner() -> None:
    assert outside_watch_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_outside_watch_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    heading = f"      - name: {MEM_OUTSIDE_STEP}\n"
    assert source.count(heading) == 1
    without = source.replace(heading, "      - name: Something else\n")
    assert outside_watch_problems(without) == [
        "the step that reads the container from outside is not there exactly once"
    ]
    shortened = source.replace(
        "--format '{{.State.OOMKilled}} {{.State.Running}} {{.State.ExitCode}}'",
        "--format '{{.State.Status}}'",
    )
    assert outside_watch_problems(shortened) == [
        "the outside step does not read OOMKilled, Running and ExitCode of the container"
    ]
    loose = source.replace(f"          {MEM_PIPEFAIL}\n", "")
    assert outside_watch_problems(loose) == [
        "the measuring step does not tee its output onto the runner under pipefail"
    ]
    from_oom = source.replace(
        '          elif [ "${running}" != "true" ]; then\n            killed=server\n',
        '          elif [ "${oom_killed}" = "true" ] || [ "${running}" != "true" ]; then\n            killed=server\n',
    )
    assert outside_watch_problems(from_oom) == ["the outside step decides who was killed from OOMKilled"]
    no_tee = source.replace(f" 2>&1 | {MEM_TEE}", "")
    assert outside_watch_problems(no_tee) == [
        "the measuring step does not tee its output onto the runner under pipefail"
    ]
    one_word = source.replace("            killed=other\n", "            killed=child\n")
    assert outside_watch_problems(one_word) == ["the outside step cannot name all five ends"]
    no_copy = source.replace(OUTSIDE_COPY, "true")
    assert outside_watch_problems(no_copy) == ["the measurements of the capped container are never copied out of it"]
    no_file = source.replace(OUTSIDE_FILE, "somewhere-else.json")
    assert outside_watch_problems(no_file) == ["the outside step leaves no measurement file on the runner"]
    any_line = source.replace(OUTSIDE_LAST_LINE, '"${RUNNER_TEMP}/memflood.log" ||')
    assert "the outside step takes killed=child from any line instead of the last flood line" in outside_watch_problems(
        any_line
    )


# -- sandbox.yml: the kernel's own victims as the gate (plan 02-41, owner 15.12.2026) -------------


def oom_gate_problems(source: str) -> list[str]:
    """The OOM records of sbx-mem judged by ci/oom_records.py, on every end, after the outside view."""
    found: list[str] = []
    steps = [step for step in _steps(source) if step.startswith(f"{OOM_GATE_STEP}\n")]
    if len(steps) != 1:
        return ["the OOM records step is not there exactly once"]
    step = steps[0]
    if not re.search(r"(?m)^ {8}if: always\(\)", step):
        found.append("the OOM records step does not run on every end of the measurement")
    if OOM_GATE_CALL not in step:
        found.append("the OOM records step does not judge the records with ci/oom_records.py")
    if f"{OOM_GATE_CALL} ||" in step:
        found.append("the OOM records step swallows the verdict")
    if source.find(f"- name: {MEM_OUTSIDE_STEP}") > source.find(f"- name: {OOM_GATE_STEP}"):
        found.append("the OOM records step runs before the outside view")
    return found


def test_the_kernel_records_of_sbx_mem_are_the_gate() -> None:
    assert oom_gate_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_oom_gate_rules_fire() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    without = source.replace(f"- name: {OOM_GATE_STEP}\n", "- name: Something else\n")
    assert oom_gate_problems(without) == ["the OOM records step is not there exactly once"]
    no_call = source.replace(OOM_GATE_CALL, "true")
    assert oom_gate_problems(no_call) == ["the OOM records step does not judge the records with ci/oom_records.py"]
    swallowed = source.replace(OOM_GATE_CALL, f"{OOM_GATE_CALL} || true")
    assert oom_gate_problems(swallowed) == ["the OOM records step swallows the verdict"]


# -- the gate of the sealed holdout (plan 04-19) and the foreign model run (plan 04-20) ----------
#
# The name of the key variable is NEVER written here: the path gate of
# tests/test_holdout_seal.py bars every module but the vault from naming it, and this
# module obeys that gate instead of tunnelling under it. The name is read out of the
# vault itself, so there is exactly one place that spells it.
#
# Until plan 04-20 exactly one workflow could name the key: gate.yml. The foreign
# model run opens the same vault (owner, 24.12.2026: "Und freigegeben", start way
# annotate.yml), so the rule is written on deliberately and in plain sight instead of
# being loosened: exactly these two files, in each exactly the one named job, on
# exactly one line taken from the secrets of the environment with the required
# approval. A third place stays red, and a self test below proves it with a copy of
# the new workflow under another name.

GATE = WORKFLOWS / "gate.yml"
ANNOTATE = WORKFLOWS / "annotate.yml"
GATE_ENVIRONMENT = "release-gate"
#: The workflows that may name the holdout key, and the one job in each that receives it.
KEY_HOLDERS = {"gate.yml": "gate", "annotate.yml": "annotate"}


def _module_at(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def vault_module() -> ModuleType:
    return _module_at("ci_eval_holdout", REPO_ROOT / "ci" / "eval" / "holdout.py")


@functools.cache
def ask_module() -> ModuleType:
    """ci/annotate/ask_models.py, the one place that spells the names of the two model keys."""
    return _module_at("ci_annotate_ask_models", REPO_ROOT / "ci" / "annotate" / "ask_models.py")


def model_key_names() -> tuple[str, ...]:
    return tuple(str(model.key_var) for model in ask_module().MODELS)


def holder_findings(name: str, source: str, job: str, key_name: str) -> list[str]:
    """Every shape of one key holder under which another job or step could receive the key."""
    found: list[str] = []
    jobs = source.split("\njobs:\n", 1)
    if len(jobs) != 2:
        return [f"{name}: carries no jobs block"]
    if key_name in jobs[0]:
        found.append(f"{name}: the key stands above the jobs block")
    names = re.findall(r"^ {2}([\w-]+):$", jobs[1], re.MULTILINE)
    if names != [job]:
        found.append(f"{name}: expected exactly the one job {job}, found {names}")
    lines = [line for line in source.splitlines() if key_name in line]
    if len(lines) != 1 or f"secrets.{key_name}" not in lines[0]:
        found.append(f"{name}: the key has to stand on exactly one line, taken from the secrets of the environment")
    if f"environment: {GATE_ENVIRONMENT}" not in jobs[1]:
        found.append(f"{name}: the {job} job does not run in the environment {GATE_ENVIRONMENT}")
    return found


def gate_key_findings(sources: dict[str, str], key_name: str, holders: dict[str, str] | None = None) -> list[str]:
    """Every workflow beside the key holders that names the holdout key variable, and every
    shape of a holder under which another job could receive it."""
    allowed = KEY_HOLDERS if holders is None else holders
    found: list[str] = []
    for name, source in sorted(sources.items()):
        if name not in allowed and key_name in source:
            found.append(f"{name}: names the holdout key variable")
    for name, job in sorted(allowed.items()):
        source = sources.get(name, "")
        if not source:
            found.append(f"{name} is missing")
            continue
        found.extend(holder_findings(name, source, job, key_name))
    return found


def test_the_gate_runs_by_hand_only_with_read_permissions() -> None:
    assert GATE.is_file(), "gate.yml is missing"
    source = GATE.read_text(encoding="utf-8")
    block = on_block(source)

    assert re.findall(r"^ {2}(\w+):", block, re.MULTILINE) == ["workflow_dispatch"]
    assert re.search(r"^permissions:\n  contents: read\n", source, re.MULTILINE), "permissions must be contents: read"


def test_only_the_one_job_of_each_key_holder_names_the_holdout_key() -> None:
    sources = {path.name: path.read_text(encoding="utf-8") for path in workflow_files()}

    assert gate_key_findings(sources, vault_module().KEY_VAR) == []


def test_self_the_gate_key_rules_fire() -> None:
    key_name = vault_module().KEY_VAR
    sources = {path.name: path.read_text(encoding="utf-8") for path in workflow_files()}
    assert gate_key_findings(sources, key_name) == []

    leaked = {**sources, "python.yml": sources["python.yml"] + f"\n# {key_name}\n"}
    assert gate_key_findings(leaked, key_name) == ["python.yml: names the holdout key variable"]

    second_job = {**sources, "gate.yml": sources["gate.yml"] + "\n  sneaky:\n    runs-on: ubuntu-24.04\n"}
    expected = "gate.yml: expected exactly the one job gate, found ['gate', 'sneaky']"
    assert gate_key_findings(second_job, key_name) == [expected]

    without = {**sources, "gate.yml": sources["gate.yml"].replace(f"secrets.{key_name}", "secrets.OTHER")}
    assert "the key has to stand on exactly one line" in " ".join(gate_key_findings(without, key_name))

    gone = dict(sources)
    del gone["gate.yml"]
    assert gate_key_findings(gone, key_name) == ["gate.yml is missing"]


def test_self_a_third_place_stays_red_even_in_the_shape_of_a_holder() -> None:
    """The rule was written on for annotate.yml and for nothing else: a perfect copy of it
    under another name, or a third workflow beside the two, is still a leak."""
    key_name = vault_module().KEY_VAR
    sources = {path.name: path.read_text(encoding="utf-8") for path in workflow_files()}

    copied = {**sources, "annotate-again.yml": sources["annotate.yml"]}
    assert gate_key_findings(copied, key_name) == ["annotate-again.yml: names the holdout key variable"]

    line = f"\n        env:\n          K: ${{{{ secrets.{key_name} }}}}\n"
    third = {**sources, "release.yml": sources["release.yml"] + line}
    assert gate_key_findings(third, key_name) == ["release.yml: names the holdout key variable"]

    # And the old rule, with gate.yml as the only holder, turns the new workflow red: the
    # writing on is a visible change of the rule, not a blind spot of it.
    old_rule = gate_key_findings(sources, key_name, {"gate.yml": "gate"})
    assert old_rule == ["annotate.yml: names the holdout key variable"]


def test_self_each_holder_is_judged_on_its_own_shape() -> None:
    key_name = vault_module().KEY_VAR
    sources = {path.name: path.read_text(encoding="utf-8") for path in workflow_files()}
    annotate = sources["annotate.yml"]

    fetch_env = "          ARCHIVE_URL: ${{ inputs.archive_url }}\n"
    second_line = annotate.replace(fetch_env, f"{fetch_env}          EARLY: ${{{{ secrets.{key_name} }}}}\n")
    assert second_line != annotate
    assert gate_key_findings({**sources, "annotate.yml": second_line}, key_name) == [
        "annotate.yml: the key has to stand on exactly one line, taken from the secrets of the environment"
    ]

    other_environment = annotate.replace(f"environment: {GATE_ENVIRONMENT}\n", "environment: open\n")
    assert gate_key_findings({**sources, "annotate.yml": other_environment}, key_name) == [
        f"annotate.yml: the annotate job does not run in the environment {GATE_ENVIRONMENT}"
    ]

    sneaky = {**sources, "annotate.yml": annotate + "\n  sneaky:\n    runs-on: ubuntu-24.04\n"}
    assert gate_key_findings(sneaky, key_name) == [
        "annotate.yml: expected exactly the one job annotate, found ['annotate', 'sneaky']"
    ]

    gone = dict(sources)
    del gone["annotate.yml"]
    assert gate_key_findings(gone, key_name) == ["annotate.yml is missing"]


# -- annotate.yml: the start way of the foreign model run (plan 04-20, owner 24.12.2026) -------

ANNOTATE_WEIGH_STEP = "Fetch the sealed archive and weigh it against the pinned digest"
ANNOTATE_MEASURE_STEP = "Open the holdout and ask both models"
ANNOTATE_UPLOAD_STEP = "Upload the sealed run, its sums and the register line"
ANNOTATE_RUNNER = "../ci/annotate/holdout_run.py"
ANNOTATE_WEIGH = "sha256sum -c -"
ANNOTATE_PIN = "ci/eval/holdout.sha256"
ANNOTATE_OUTSIDE = "${RUNNER_TEMP}/annotate"
ANNOTATE_ARTIFACT = "${{ runner.temp }}/annotate/out"
ANNOTATE_CAP_ENV = "MAX_USD: ${{ inputs.max_usd }}"
ANNOTATE_CAP_ARG = '--max-usd "${MAX_USD}"'
_SECRET = re.compile(r"secrets\.([A-Za-z0-9_]+)")


def step_named(source: str, name: str) -> tuple[int, str] | None:
    """The position and the text of the one step with this name, comment lines left out."""
    for index, step in enumerate(_steps(_without_comments(source))):
        if step.startswith(f"{name}\n"):
            return (index, step)
    return None


def _trigger_findings(source: str) -> list[str]:
    found: list[str] = []
    block = on_block(source)
    if re.findall(r"^ {2}(\w+):", block, re.MULTILINE) != ["workflow_dispatch"]:
        found.append("annotate.yml: starts by other means than by hand")
    for name in ("archive_url", "reason", "max_usd"):
        if not re.search(rf"^ {{6}}{name}:\n(?: {{8}}.*\n)*? {{8}}required: true\n", block, re.MULTILINE):
            found.append(f"annotate.yml: the input {name} is missing or not required")
    if not re.search(r"^permissions:\n  contents: read\n(?=\S|\n)", source, re.MULTILINE):
        found.append("annotate.yml: the permissions are not contents: read alone")
    if re.search(r"^ {4}permissions:", source, re.MULTILINE):
        found.append("annotate.yml: a job widens the permissions")
    if "persist-credentials: false" not in source:
        found.append("annotate.yml: the checkout keeps its token")
    if not re.search(r"^concurrency:\n  group: release-gate\n  cancel-in-progress: false\n", source, re.MULTILINE):
        found.append("annotate.yml: a second run could open the vault or spend at the same time")
    return found


def _step_findings(source: str, key_names: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    bare = _without_comments(source)
    weigh = step_named(source, ANNOTATE_WEIGH_STEP)
    measure = step_named(source, ANNOTATE_MEASURE_STEP)
    upload = step_named(source, ANNOTATE_UPLOAD_STEP)
    if weigh is None:
        found.append("annotate.yml: the archive is never weighed")
    elif ANNOTATE_WEIGH not in weigh[1] or ANNOTATE_PIN not in weigh[1] or ANNOTATE_OUTSIDE not in weigh[1]:
        found.append("annotate.yml: the archive is not weighed with sha256sum against the pin, outside the checkout")
    if measure is None:
        found.append("annotate.yml: there is no measurement step")
    else:
        if weigh is not None and weigh[0] > measure[0]:
            found.append("annotate.yml: the archive is weighed after it was opened")
        if ANNOTATE_RUNNER not in measure[1]:
            found.append("annotate.yml: the measurement does not go through the runner with the pdf reader")
        if f'--workdir "{ANNOTATE_OUTSIDE}' not in measure[1] or f'--out "{ANNOTATE_OUTSIDE}' not in measure[1]:
            found.append("annotate.yml: the run folder lies inside the checkout")
        # Fix A: ein gescheiterter Lauf geht versiegelt hinaus, bleibt aber rot.
        swallowed = "continue-on-error" in measure[1] or "|| true" in measure[1]
        if swallowed or "set -euo pipefail" not in measure[1]:
            found.append("annotate.yml: a failed run could pass as green")
        # Weg C (Owner 24.12.2026): der Deckel ist Pflicht und kommt aus der Eingabe des Starts.
        if ANNOTATE_CAP_ENV not in measure[1] or ANNOTATE_CAP_ARG not in measure[1]:
            found.append("annotate.yml: the run is started without the cost cap of the dispatch")
        named = sorted(set(_SECRET.findall(measure[1])))
        if named != sorted(key_names):
            found.append(f"annotate.yml: the measurement step takes the secrets {named}")
    if "ask_models.py" in bare:
        found.append("annotate.yml: ask_models.py is started directly, and its own reader refuses every pdf")
    outside = [
        step for step in _steps(bare) if _SECRET.search(step) and not step.startswith(f"{ANNOTATE_MEASURE_STEP}\n")
    ]
    if outside or _SECRET.search(bare.split("\n    steps:\n", 1)[0]):
        found.append("annotate.yml: a secret stands outside the measurement step")
    if upload is None:
        found.append("annotate.yml: nothing of the run leaves the runner")
    elif "if: always()" not in upload[1] or ANNOTATE_ARTIFACT not in upload[1]:
        found.append("annotate.yml: the register line could stay behind on a red run")
    return found


def annotate_findings(source: str, key_names: tuple[str, ...]) -> list[str]:
    """Everything that would let the foreign model run start, open or spend otherwise than planned."""
    return _trigger_findings(source) + _step_findings(source, key_names)


def annotate_source() -> str:
    assert ANNOTATE.is_file(), "annotate.yml is missing"
    return ANNOTATE.read_text(encoding="utf-8")


def annotate_keys() -> tuple[str, ...]:
    return (str(vault_module().KEY_VAR), *model_key_names())


def test_the_annotate_run_starts_by_hand_weighs_first_and_keeps_the_secrets_in_one_step() -> None:
    assert annotate_findings(annotate_source(), annotate_keys()) == []


def test_only_annotate_yml_names_the_two_model_keys() -> None:
    names = model_key_names()
    assert len(names) == 2

    named = {
        (path.name, key)
        for path in workflow_files()
        for key in names
        if key in path.read_text(encoding="utf-8") and path.name != "annotate.yml"
    }

    assert named == set()
    # Positive control: each name stands in annotate.yml, on exactly one line, out of the secrets.
    source = annotate_source()
    for key in names:
        lines = [line for line in source.splitlines() if key in line]
        assert len(lines) == 1, key
        assert f"secrets.{key}" in lines[0], key


def test_self_the_annotate_trigger_rules_fire() -> None:
    source = annotate_source()
    keys = annotate_keys()
    assert annotate_findings(source, keys) == []

    on_push = source.replace(
        "on:\n  workflow_dispatch:\n", "on:\n  push:\n    branches: [main]\n  workflow_dispatch:\n"
    )
    assert on_push != source
    assert annotate_findings(on_push, keys) == ["annotate.yml: starts by other means than by hand"]

    head, _, rest = source.partition("      reason:\n")
    optional = head.replace("        required: true\n", "        required: false\n") + "      reason:\n" + rest
    assert optional != source
    assert annotate_findings(optional, keys) == ["annotate.yml: the input archive_url is missing or not required"]

    wider = source.replace("permissions:\n  contents: read\n", "permissions:\n  contents: write\n")
    assert annotate_findings(wider, keys) == ["annotate.yml: the permissions are not contents: read alone"]
    environment = "    environment: release-gate\n"
    widened_job = source.replace(environment, f"{environment}    permissions:\n      contents: write\n")
    assert annotate_findings(widened_job, keys) == ["annotate.yml: a job widens the permissions"]

    token = source.replace("persist-credentials: false", "persist-credentials: true")
    assert annotate_findings(token, keys) == ["annotate.yml: the checkout keeps its token"]

    parallel = source.replace("  cancel-in-progress: false\n", "  cancel-in-progress: true\n")
    assert annotate_findings(parallel, keys) == [
        "annotate.yml: a second run could open the vault or spend at the same time"
    ]


def test_self_the_annotate_order_and_secret_rules_fire() -> None:
    source = annotate_source()
    keys = annotate_keys()

    unweighed = source.replace(ANNOTATE_WEIGH, "true -")
    assert annotate_findings(unweighed, keys) == [
        "annotate.yml: the archive is not weighed with sha256sum against the pin, outside the checkout"
    ]

    weigh_at = source.index(f"      - name: {ANNOTATE_WEIGH_STEP}\n")
    measure_at = source.index(f"      - name: {ANNOTATE_MEASURE_STEP}\n")
    upload_at = source.index(f"      - name: {ANNOTATE_UPLOAD_STEP}\n")
    weigh_text = source[weigh_at:measure_at]
    measure_text = source[measure_at:upload_at]
    swapped = source[:weigh_at] + measure_text + weigh_text + source[upload_at:]
    assert annotate_findings(swapped, keys) == ["annotate.yml: the archive is weighed after it was opened"]

    no_weigh = source[:weigh_at] + measure_text + source[upload_at:]
    assert annotate_findings(no_weigh, keys) == ["annotate.yml: the archive is never weighed"]

    direct = source.replace(ANNOTATE_RUNNER, "../ci/annotate/ask_models.py")
    assert annotate_findings(direct, keys) == [
        "annotate.yml: the measurement does not go through the runner with the pdf reader",
        "annotate.yml: ask_models.py is started directly, and its own reader refuses every pdf",
    ]

    inside = source.replace(f'--workdir "{ANNOTATE_OUTSIDE}', '--workdir "../ci/eval/out/annotate')
    assert annotate_findings(inside, keys) == ["annotate.yml: the run folder lies inside the checkout"]

    one_key_less = source.replace(f"secrets.{keys[2]}", "secrets.UNRELATED")
    assert annotate_findings(one_key_less, keys) == [
        f"annotate.yml: the measurement step takes the secrets {sorted([*keys[:2], 'UNRELATED'])}"
    ]

    fetch_env = "          ARCHIVE_URL: ${{ inputs.archive_url }}\n"
    early = source.replace(fetch_env, f"{fetch_env}          TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}\n")
    assert early != source
    assert annotate_findings(early, keys) == ["annotate.yml: a secret stands outside the measurement step"]

    timeout = "    timeout-minutes:"
    job_env = source.replace(timeout, f"    env:\n      T: ${{{{ secrets.GITHUB_TOKEN }}}}\n{timeout}")
    assert job_env != source
    assert annotate_findings(job_env, keys) == ["annotate.yml: a secret stands outside the measurement step"]

    red_run = source.replace("        if: always()\n", "")
    assert red_run != source
    assert annotate_findings(red_run, keys) == ["annotate.yml: the register line could stay behind on a red run"]


def test_self_a_failed_run_cannot_pass_as_green() -> None:
    source = annotate_source()
    keys = annotate_keys()
    call = '            --reason "${ANNOTATE_REASON}"\n'
    assert call in source

    swallowed = source.replace(call, '            --reason "${ANNOTATE_REASON}" || true\n')
    tolerated = source.replace(
        f"      - name: {ANNOTATE_MEASURE_STEP}\n",
        f"      - name: {ANNOTATE_MEASURE_STEP}\n        continue-on-error: true\n",
    )
    lenient = source.replace(
        "          set -euo pipefail\n          uv run python -I ../ci/annotate",
        "          uv run python -I ../ci/annotate",
    )
    for changed in (swallowed, tolerated, lenient):
        assert changed != source
        assert annotate_findings(changed, keys) == ["annotate.yml: a failed run could pass as green"]


def test_self_the_cost_cap_rules_fire() -> None:
    source = annotate_source()
    keys = annotate_keys()

    head, _, rest = source.partition("      max_usd:\n")
    assert rest
    no_input = head + rest.split("\n", 3)[-1]
    assert "max_usd:" not in on_block(no_input)
    assert "annotate.yml: the input max_usd is missing or not required" in annotate_findings(no_input, keys)

    no_arg = source.replace(f"            {ANNOTATE_CAP_ARG} \\\n", "")
    assert no_arg != source
    assert annotate_findings(no_arg, keys) == ["annotate.yml: the run is started without the cost cap of the dispatch"]

    no_env = source.replace(f"          {ANNOTATE_CAP_ENV}\n", "")
    assert no_env != source
    assert annotate_findings(no_env, keys) == ["annotate.yml: the run is started without the cost cap of the dispatch"]


# -- gate.yml weighs the archive before it is opened (plan 04-30, hint 3 of 04-SECURITY.md) ----------
#
# open_sealed weighs the archive itself, so this is the second line; the first one is the
# order of the steps: sha256sum against the pin of the tree, then the measurement, and the
# measurement opens exactly the file that was weighed. The weighed file is read out of the
# weighing step (the path behind curl -o that is handed to sha256sum), never written here.

GATE_WEIGH_STEP = "Fetch the sealed archive and weigh it against the pinned digest"
GATE_MEASURE_STEP = "Open the holdout and run the measurement"
GATE_WEIGH = "sha256sum -c -"
GATE_PIN = "ci/eval/holdout.sha256"
#: The selftests of the rule below, each a mutation of the real gate.yml (never of the file).
GATE_ORDER_CASES = ("swapped", "no_sha256sum", "no_pin", "other_archive", "no_weighing")


def weighed_file(step: str) -> str | None:
    """The file the weighing step fetches with curl -o and hands to sha256sum, or None."""
    fetched = re.search(r"curl\b[^\n]*\s-o\s+(\S+)", step)
    if fetched is None:
        return None
    path = fetched.group(1)
    if not re.search(rf"{re.escape(path)}\"?\s*\|\s*{re.escape(GATE_WEIGH)}", step):
        return None
    return path


def gate_order_findings(source: str) -> list[str]:
    """Everything that would let gate.yml open an archive it has not weighed against the pin."""
    found: list[str] = []
    weigh = step_named(source, GATE_WEIGH_STEP)
    measure = step_named(source, GATE_MEASURE_STEP)
    weighed = None
    if weigh is None:
        found.append("gate.yml: the archive is never weighed")
    else:
        if GATE_WEIGH not in weigh[1] or GATE_PIN not in weigh[1]:
            found.append("gate.yml: the archive is not weighed with sha256sum against the pin")
        weighed = weighed_file(weigh[1])
        if weighed is None:
            found.append("gate.yml: the weighed file is not the fetched one")
    if measure is None:
        found.append("gate.yml: there is no measurement step")
        return found
    if weigh is not None and weigh[0] > measure[0]:
        found.append("gate.yml: the archive is weighed after it was opened")
    # The measurement runs in backend/, the weighing in the root of the checkout.
    opened = re.findall(r"--archive\s+(\S+)", measure[1])
    in_backend = "working-directory: backend" in measure[1]
    if weighed is not None and (not in_backend or opened != [f"../{weighed}"]):
        found.append("gate.yml: the measurement opens another file than the weighed one")
    return found


def step_block(source: str, name: str) -> str:
    """The text of one step of a workflow, from its name line to the next step or comment."""
    found = re.search(rf"(?ms)^ {{6}}- name: {re.escape(name)}\n.*?(?=^ {{6}}- name: |^ {{6}}#|\Z)", source)
    assert found is not None, name
    return found.group(0)


def gate_order_mutation(source: str, case: str) -> str:
    """The real gate.yml with one defect of the given case built in."""
    weigh = step_block(source, GATE_WEIGH_STEP)
    measure = step_block(source, GATE_MEASURE_STEP)
    if case == "swapped":
        mutated = source.replace(weigh, "\x00").replace(measure, weigh).replace("\x00", measure)
    elif case == "no_sha256sum":
        mutated = source.replace(weigh, weigh.replace(GATE_WEIGH, "cat"))
    elif case == "no_pin":
        mutated = source.replace(weigh, weigh.replace(GATE_PIN, "ci/eval/other.sha256"))
    elif case == "other_archive":
        mutated = source.replace(measure, measure.replace("fetched.sealed", "unweighed.sealed"))
    elif case == "no_weighing":
        mutated = source.replace(weigh, "")
    else:
        raise AssertionError(case)
    assert mutated != source, case
    return mutated


def test_gate_yml_weighs_the_archive_against_the_pin_before_it_is_opened() -> None:
    assert gate_order_findings(GATE.read_text(encoding="utf-8")) == []


def test_self_the_gate_order_rule_fires_on_swapped_steps() -> None:
    source = gate_order_mutation(GATE.read_text(encoding="utf-8"), "swapped")
    assert "gate.yml: the archive is weighed after it was opened" in gate_order_findings(source)


@pytest.mark.parametrize("case", ["no_sha256sum", "no_pin"])
def test_self_the_gate_order_rule_fires_on_a_weighing_without_sha256sum_or_pin(case: str) -> None:
    source = gate_order_mutation(GATE.read_text(encoding="utf-8"), case)
    assert "gate.yml: the archive is not weighed with sha256sum against the pin" in gate_order_findings(source)


def test_self_the_gate_order_rule_fires_on_a_measurement_of_another_file() -> None:
    source = gate_order_mutation(GATE.read_text(encoding="utf-8"), "other_archive")
    assert "gate.yml: the measurement opens another file than the weighed one" in gate_order_findings(source)


def test_self_the_gate_order_rule_fires_without_a_weighing_step() -> None:
    source = gate_order_mutation(GATE.read_text(encoding="utf-8"), "no_weighing")
    assert "gate.yml: the archive is never weighed" in gate_order_findings(source)


def test_self_every_case_of_the_gate_order_rule_is_tested() -> None:
    source = GATE.read_text(encoding="utf-8")
    assert all(gate_order_findings(gate_order_mutation(source, case)) for case in GATE_ORDER_CASES)


# -- the step logs of sandbox.yml and python.yml (plan 04-30, hint 5 of 04-SECURITY.md) -------------
#
# The steps that build and check the leak zoo tee what they print into a folder under
# RUNNER_TEMP, and a last step with if: always() hands that folder to the step-log mode of
# ci/canary.sh. GitHub starts run: without pipefail, so a tee would hide a failed command:
# every such step begins with set -euo pipefail. The file holds the output WITHOUT the
# masking of GitHub, so no upload step may name its folder.

STEP_LOG_DIR = "${RUNNER_TEMP}/step-logs"
STEP_LOG_TEE = f'tee -a "{STEP_LOG_DIR}/'
STEP_LOG_MKDIR = f'mkdir -p "{STEP_LOG_DIR}"'
STEP_LOG_SCAN = "Scan the step logs for the canary"
STEP_LOG_MODE = "ci/canary.sh --step-logs"
STEP_LOG_STEPS: dict[str, tuple[str, ...]] = {
    "sandbox.yml": (
        "Make the index fixtures",
        "Build the leak zoo, stage A",
        "Build the leak zoo, the MRC substitute",
        "Run the container tests",
    ),
    "python.yml": ("Tests", "Baseline report of the eval harness"),
}


def run_script(step: str) -> str:
    """The script of a step as bash gets it: the block below run: |, unindented, or the one line."""
    block = re.search(r"(?m)^ {8}run: \|\n((?: {10}.*\n|\n)*)", step + "\n")
    if block is not None:
        return "".join(line[10:] for line in block.group(1).splitlines(keepends=True))
    single = re.search(r"(?m)^ {8}run: (.+)$", step)
    return f"{single.group(1)}\n" if single is not None else ""


def step_log_findings(source: str, workflow: str) -> list[str]:
    """Everything that would let a step of the zoo print the canary unseen, or let its log out."""
    found: list[str] = []
    scan = step_named(source, STEP_LOG_SCAN)
    for name in STEP_LOG_STEPS[workflow]:
        step = step_named(source, name)
        if step is None:
            found.append(f"{workflow}: the step {name!r} is missing")
            continue
        script = run_script(step[1])
        if not script.startswith("set -euo pipefail\n"):
            found.append(f"{workflow}: the step {name!r} does not begin with set -euo pipefail")
        if STEP_LOG_TEE not in script or STEP_LOG_MKDIR not in script:
            found.append(f"{workflow}: the step {name!r} does not tee its output into the step logs")
        elif script.index(STEP_LOG_MKDIR) > script.index(STEP_LOG_TEE):
            found.append(f"{workflow}: the step {name!r} tees before the folder exists")
        if scan is not None and scan[0] < step[0]:
            found.append(f"{workflow}: the step logs are scanned before {name!r}")
    if scan is None:
        found.append(f"{workflow}: no step scans the step logs for the canary")
    else:
        if "if: always()" not in scan[1]:
            found.append(f"{workflow}: the scan of the step logs does not run on a red job")
        if f'{STEP_LOG_MODE} "{STEP_LOG_DIR}"' not in run_script(scan[1]):
            found.append(f"{workflow}: the scan does not hand the step logs to ci/canary.sh")
    if source.count("--step-logs") != 1:
        found.append(f"{workflow}: the step-log mode is named {source.count('--step-logs')} times")
    uploads = [step for step in re.split(r"(?m)^ {6}- name: ", source)[1:] if "upload-artifact" in step]
    if any("step-logs" in step for step in uploads):
        found.append(f"{workflow}: an upload step names the folder of the step logs")
    return found


def workflow_text(workflow: str) -> str:
    return (WORKFLOWS / workflow).read_text(encoding="utf-8")


def test_the_steps_of_the_zoo_tee_their_output_and_the_last_step_scans_it() -> None:
    assert step_log_findings(workflow_text("sandbox.yml"), "sandbox.yml") == []
    assert step_log_findings(workflow_text("python.yml"), "python.yml") == []


def test_python_yml_tees_exactly_the_two_steps() -> None:
    assert workflow_text("python.yml").count(f'tee -a "{STEP_LOG_DIR}') == 2


@pytest.mark.parametrize("workflow", sorted(STEP_LOG_STEPS))
def test_self_the_step_log_rule_fires_on_a_step_without_pipefail_or_tee(workflow: str) -> None:
    source = workflow_text(workflow)
    for name in STEP_LOG_STEPS[workflow]:
        block = step_block(source, name)
        loose = source.replace(block, block.replace("set -euo pipefail\n", "set -eu\n", 1))
        assert loose != source, name
        assert f"{workflow}: the step {name!r} does not begin with set -euo pipefail" in step_log_findings(
            loose, workflow
        )
        untold = source.replace(block, block.replace(STEP_LOG_TEE, 'tee -a "${RUNNER_TEMP}/elsewhere/'))
        assert untold != source, name
        assert f"{workflow}: the step {name!r} does not tee its output into the step logs" in step_log_findings(
            untold, workflow
        )


@pytest.mark.parametrize("workflow", sorted(STEP_LOG_STEPS))
def test_self_the_step_log_rule_fires_on_the_scan_step(workflow: str) -> None:
    source = workflow_text(workflow)
    scan = step_block(source, STEP_LOG_SCAN)

    gone = source.replace(scan, "")
    assert f"{workflow}: no step scans the step logs for the canary" in step_log_findings(gone, workflow)
    fair_weather = source.replace(scan, scan.replace("        if: always()\n", ""))
    assert fair_weather != source
    assert f"{workflow}: the scan of the step logs does not run on a red job" in step_log_findings(
        fair_weather, workflow
    )
    first = step_block(gone, STEP_LOG_STEPS[workflow][0])
    early = gone.replace(first, scan + first)
    assert f"{workflow}: the step logs are scanned before {STEP_LOG_STEPS[workflow][0]!r}" in step_log_findings(
        early, workflow
    )
    twice = source.replace(scan, scan + scan)
    assert f"{workflow}: the step-log mode is named 2 times" in step_log_findings(twice, workflow)


@pytest.mark.parametrize("workflow", sorted(STEP_LOG_STEPS))
def test_self_the_step_log_rule_fires_on_an_upload_of_the_folder(workflow: str) -> None:
    source = workflow_text(workflow)
    steps = re.split(r"(?m)^(?= {6}- name: )", source)
    index = next(number for number, step in enumerate(steps) if "upload-artifact" in step)
    steps[index] = re.sub(
        r"(?m)^ {10}path: .*$", lambda line: f"{line.group(0)}\n            {STEP_LOG_DIR}/", steps[index], count=1
    )
    leaked = "".join(steps)
    assert leaked != source

    assert f"{workflow}: an upload step names the folder of the step logs" in step_log_findings(leaked, workflow)


# -- php.yml: the PHPUnit suite on SQLite and on MariaDB (plan 04-40), on every server (plan 04-45) --

# (server branch, PHP, database, expected skip): every Nextcloud of php/appinfo/info.xml has a leg.
PHPUNIT_LEGS = [
    ("stable33", "8.2", "sqlite", ""),
    ("stable34", "8.2", "mariadb", "testHoldingAJobWritesItsRow"),
    ("stable34", "8.2", "sqlite", ""),
    ("stable35", "8.3", "sqlite", ""),
]
_PHPUNIT_LEG = re.compile(
    r"^ {10}- server-version: (\w+)\n {12}php-version: '([0-9.]+)'\n {12}database: (\w+)\n"
    r" {12}skipped: '(\w*)'\n {12}leg: '([^']*)'$",
    re.MULTILINE,
)
# The classes that ask the real database or real files; a leg without them proves nothing.
DATABASE_CLASSES = ("NotificationRaceTest", "JobServiceTest", "PublishWithdrawalTest", "QueueMapperTest")
# Asks PHP for every route the server opens to an ExApp; without it only the text gate is left.
REQUIRED_CLASSES = (*DATABASE_CLASSES, "BackendRoutesTest")
_MARIADB_IMAGE = re.compile(r"'(mariadb:[^']+)'")


def phpunit_findings(source: str, deploy: str) -> list[str]:
    source = _without_comments(source)
    job = job_text(source, "phpunit")
    findings = []
    legs = _PHPUNIT_LEG.findall(job)
    if sorted(leg[:4] for leg in legs) != PHPUNIT_LEGS or job.count("- server-version: ") != len(PHPUNIT_LEGS):
        findings.append(f"the suite runs on {legs}")
    if len({leg[4] for leg in legs}) != len(legs) or "    name: PHPUnit over the PHP app${{ matrix.leg }}\n" not in job:
        findings.append("two legs share a name")
    if (
        "      SERVER_VERSION: ${{ matrix.server-version }}\n" not in job
        or "          ref: ${{ env.SERVER_VERSION }}\n" not in job
        or "          php-version: ${{ matrix.php-version }}\n" not in job
    ):
        findings.append("a leg does not use its server or its PHP")
    images = _MARIADB_IMAGE.findall(job)
    if len(images) != 1 or not re.fullmatch(r"mariadb:[0-9.]+@sha256:[0-9a-f]{64}", images[0]):
        findings.append("the MariaDB service is not pinned by digest")
    elif images != _MARIADB_IMAGE.findall(_without_comments(deploy)):
        findings.append("php.yml and deploy-harp.yml use another MariaDB")
    if "--database=mysql" not in job or 'test "$(./occ config:system:get dbtype)" = "mysql"' not in job:
        findings.append("the MariaDB leg does not install on MariaDB")
    proof = [step for step in steps_of(job) if "EXPECTED_SKIPPED" in step and "exit($failed ? 1 : 0);" in step]
    if len(proof) != 1 or "if:" in proof[0] or "continue-on-error" in job:
        findings.append("nothing proves that the database tests ran")
    findings += [f"{name} is not asked for" for name in REQUIRED_CLASSES if not proof or f'"{name}"' not in proof[0]]
    if "--filter" in job or "--exclude" in job:
        findings.append("the suite does not run whole")
    rights = re.findall(r"^permissions:\n((?: {2}.*\n)+)", source, re.MULTILINE)
    if "secrets." in source or "permissions:" in job or rights != ["  contents: read\n"]:
        findings.append("php.yml reaches further than reading the repository")
    return findings


def php_source() -> str:
    return (WORKFLOWS / "php.yml").read_text(encoding="utf-8")


def test_the_phpunit_suite_runs_on_sqlite_and_on_mariadb() -> None:
    assert phpunit_findings(php_source(), deploy_source()) == []


def test_the_phpunit_suite_runs_on_every_promised_nextcloud() -> None:
    info = (REPO_ROOT / "php" / "appinfo" / "info.xml").read_text(encoding="utf-8")
    promised = re.search(r'<nextcloud min-version="(\d+)" max-version="(\d+)"/>', info)

    assert promised is not None
    versions = range(int(promised[1]), int(promised[2]) + 1)
    assert {leg[0] for leg in PHPUNIT_LEGS} == {f"stable{version}" for version in versions}


@pytest.mark.parametrize(
    ("old", "new", "finding"),
    [
        ("            database: mariadb\n", "            database: sqlite\n", "the suite runs on"),
        ("- server-version: stable33", "- server-version: stable34", "the suite runs on"),
        ("php-version: '8.3'", "php-version: '8.2'", "the suite runs on"),
        ("leg: ' on Nextcloud 35'", "leg: ' on Nextcloud 33'", "two legs share a name"),
        ("SERVER_VERSION: ${{ matrix.server-version }}", "SERVER_VERSION: stable34", "a leg does not use its server"),
        ("ref: ${{ env.SERVER_VERSION }}", "ref: stable34", "a leg does not use its server"),
        ("php-version: ${{ matrix.php-version }}", "php-version: '8.2'", "a leg does not use its server"),
        ("skipped: 'testHoldingAJobWritesItsRow'", "skipped: ''", "the suite runs on"),
        ("@sha256:c4124d1a", "@sha256:0", "the MariaDB service is not pinned by digest"),
        ("@sha256:c4124d1a", "@sha256:c4124d1b", "php.yml and deploy-harp.yml use another MariaDB"),
        ("--database=mysql", "--database=sqlite", "the MariaDB leg does not install on MariaDB"),
        ("exit($failed ? 1 : 0);", "exit(0);", "nothing proves that the database tests ran"),
        ('"NotificationRaceTest", ', "", "NotificationRaceTest is not asked for"),
        ("--log-junit", "--filter SuffixTest --log-junit", "the suite does not run whole"),
        ("  contents: read\n", "  contents: write\n", "php.yml reaches further than reading the repository"),
    ],
)
def test_self_the_phpunit_rule_fires(old: str, new: str, finding: str) -> None:
    source = php_source()
    assert old in source

    assert any(found.startswith(finding) for found in phpunit_findings(source.replace(old, new), deploy_source()))
