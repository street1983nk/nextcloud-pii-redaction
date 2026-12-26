"""The acceptance suite under ci/playwright/ holds the UI-SPEC test contract.

Read as text, no browser:

- playwright.config.ts names exactly the twelve projects of the grid (English
  375/768/1280 light and dark plus high contrast at 1280, German de_DE and
  French at 375 light and 1280 dark, German "de" at 375 light).
- @playwright/test is pinned exactly, in package.json and in the lock file.
- Every surface of the screenshot grid has screenshot() calls, and every state
  of the grid that has a fixed name appears as that name in the spec of its
  surface.
- admin.spec.ts carries the six tags of the drift steps (plan 18), and the
  main Playwright step of deploy-harp.yml leaves exactly those out.
- The closed lists the specs may forge from mirror php/lib/Model value by
  value, so page.route can never show a state the server does not know.
- No fixed waits (waitForTimeout) and no test.only in the specs.
- Every forged refusal of the pre-check and protection_broken asserts its
  title and remedy against the shipped catalogue (REFUSAL_TEXTS, same pairs
  as failure() in ReviewPlaceholder.vue), the two hints of the ready state
  assert their sentence, and translated() is defined once, in helpers.ts
  (plan 02-39, L-02-18).
- The toast of the limit per user asserts its own sentence and the absence of
  the general one, and the global timeout of the run stays under the job
  ceiling of deploy-harp.yml.
- Plan 03-16 (D-03-01): the word list HINT_TYPES of helpers.ts is exactly
  HintType of the backend, a forged hint is checked against it, the labels of
  review.spec.ts are the ones of hintWords.ts and stand in every catalogue,
  the state hinweise-alle-woerter asserts every word through translated(),
  and the two index stages assert their lines.

Each check is a function that returns its problems; the self tests feed it a
broken copy and expect it to complain.
"""

import json
import re
from pathlib import Path

from pii_redaction_backend.index.model import HintType
from tests.conftest import REPO_ROOT

SUITE = REPO_ROOT / "ci" / "playwright"
MODEL = REPO_ROOT / "php" / "lib" / "Model"
VUE_REVIEW = REPO_ROOT / "php" / "src" / "ReviewPlaceholder.vue"
START_TOAST = REPO_ROOT / "php" / "src" / "startToast.ts"
HINT_WORDS_TS = REPO_ROOT / "php" / "src" / "hintWords.ts"
L10N = REPO_ROOT / "php" / "l10n"
DEPLOY = REPO_ROOT / ".github" / "workflows" / "deploy-harp.yml"
PLAYWRIGHT_VERSION = "1.66.0"

PROJECTS = (
    "en-w375-light",
    "en-w375-dark",
    "en-w768-light",
    "en-w768-dark",
    "en-w1280-light",
    "en-w1280-dark",
    "en-w1280-contrast",
    "de-w375-light",
    "de-w1280-dark",
    "fr-w375-light",
    "fr-w1280-dark",
    "de-du-w375-light",
)

# The screenshot grid of the UI-SPEC: surface -> spec file and the states with
# a fixed name. States built from a list (ready per format, failure per
# reason) are covered by the list checks below.
GRID: dict[str, tuple[str, tuple[str, ...]]] = {
    "dateien": (
        "fileaction.spec.ts",
        (
            "menue-pdf",
            "menue-download-gesperrt",
            "toast-als-naechstes",
            "toast-n-davor",
            "toast-laeuft-schon",
            "toast-backend-nicht-bereit",
            "toast-download-gesperrt",
            "toast-nicht-verfuegbar",
            "toast-format",
            "toast-allgemein",
            # Plan 02-39: the limit per user (L-02-11, plan 02-32), forged 429.
            "toast-wiederholungsgrenze",
            "kopie-in-liste",
        ),
    ),
    "pruefseite": (
        "review.spec.ts",
        (
            "warteschlange-als-naechstes",
            "warteschlange-n-davor",
            "warteschlange-backend-nicht-bereit",
            "lauf-waiting",
            "lauf-fetching",
            "lauf-converting",
            "lauf-rendering",
            "seite-nicht-abrufbar",
            "kopie-wird-angelegt",
            "kopie-angelegt",
            "original-geaendert",
            "original-geloescht",
            "download-gesperrt",
            "abgelaufen",
            "nicht-verfuegbar-fremd",
            "nicht-verfuegbar-acl",
            "nicht-verfuegbar-freigabe-entzogen",
            "stand-nicht-aktualisiert",
            "sitzung-abgelaufen",
            "bereit-backend-nicht-bereit",
            # Plan 02-23: a refusal of the pre-check and the signature notice,
            # both on real runs of the files of ci/make_corpus.py --e2e.
            "abgelehnt-wrong_type",
            "signatur-bestaetigen",
            "signatur-bestaetigt-bereit",
            # Plan 02-39 (L-02-18): the two hints of the ready state, forged.
            "bereit-makros-entfernt",
            "bereit-besitzerschutz-entfaellt",
            # Plan 03-16 (D-03-01): the two stages of the index, forged.
            "lauf-indexing",
            "lauf-reading_images",
            # Plan 03-16: content the page image does not show, forged.
            "hinweise-liste",
            "hinweise-sprung",
            "hinweise-kenntnisnahme",
            "hinweise-gesperrt-409",
            "hinweise-alle-woerter",
        ),
    ),
    "benachrichtigung": ("notification.spec.ts", ("popover",)),
    "kopie": ("review.spec.ts", ("erste-seite",)),
    "admin": (
        "admin.spec.ts",
        (
            "ok",
            "pruefung-laeuft",
            "neupruefung-gescheitert",
            "version_patch_differs",
            "version_drift",
            "companion_missing",
        ),
    ),
}

# Lists inside the specs that expand into states of the grid.
EXPANDED: dict[str, tuple[str, ...]] = {
    "review.spec.ts": (
        "render_failed",
        "out_of_memory",
        "repeatedly_stuck",
        "backend_state_lost",
        "target_not_writable",
        "render_timeout",
        "protection_broken",
        # Plan 03-16: the failure of the index child (03-TEXTS.md Gruppe 5).
        "index_failed",
        # Plan 04-44: the copy that found no room, and the original out of reach.
        "storage_full",
        "not_readable",
        # Plan 02-39: the forged refusals of the pre-check (REFUSAL_REASONS).
        "`abgelehnt-${reason}`",
        "encrypted_pdf",
        "encrypted_document",
        "damaged",
        "too_large",
        "too_many_pages",
        "unsafe_content",
        "unsupported_format",
        "protection_missing",
        "'pdf'",
        "'docx'",
        "'odt'",
    ),
    "admin.spec.ts": (
        "backend_missing",
        "backend_disabled",
        "backend_unreachable",
        "no_app_api",
        # Plan 02-39: reduced protection, one picture per layer word.
        "const DEGRADED_PREFIX = 'geminderter-schutz-';",
        "screenshot(page, 'admin', DEGRADED_PREFIX + layer, testInfo)",
        "'seccomp'",
        "'landlock'",
        "'landlock_scope'",
        "'jail'",
    ),
    "notification.spec.ts": ("review_ready", "job_failed", "job_stale", "copy_created"),
}

DRIFT_TAGS = ("@patch", "@drift", "@missing", "@disabled", "@unreachable", "@noappapi")


def read(name: str) -> str:
    return (SUITE / name).read_text(encoding="utf-8")


def specs() -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8") for path in sorted(SUITE.glob("*.spec.ts"))}


# -- checks ----------------------------------------------------------------------


def project_problems(config: str) -> list[str]:
    names = re.findall(r"\bname: '([^']+)'", config)
    problems = [f"project {name} is missing" for name in PROJECTS if name not in names]
    problems += [f"project {name} is not in the grid" for name in names if name not in PROJECTS]
    if len(names) != len(PROJECTS):
        problems.append(f"{len(names)} projects instead of {len(PROJECTS)}")
    if not re.search(r"\bworkers: 1\b", config):
        problems.append("more than one worker")
    return problems


def pin_problems(package: str, lock: str) -> list[str]:
    problems = []
    wanted = json.loads(package).get("devDependencies", {}).get("@playwright/test")
    if wanted != PLAYWRIGHT_VERSION:
        problems.append(f"@playwright/test is {wanted!r}, not exactly {PLAYWRIGHT_VERSION}")
    locked = json.loads(lock).get("packages", {}).get("node_modules/@playwright/test", {}).get("version")
    if locked != PLAYWRIGHT_VERSION:
        problems.append(f"the lock file holds @playwright/test {locked!r}")
    return problems


def grid_problems(texts: dict[str, str]) -> list[str]:
    problems = []
    for surface, (spec, states) in GRID.items():
        text = texts.get(spec, "")
        if not re.search(rf"screenshot\(page, '{surface}',", text):
            problems.append(f"surface {surface} has no screenshot() in {spec}")
        problems += [f"state {surface}/{state} is missing in {spec}" for state in states if f"'{state}'" not in text]
    for spec, needles in EXPANDED.items():
        text = texts.get(spec, "")
        problems += [f"{needle} is missing in {spec}" for needle in needles if needle not in text]
    return problems


def tag_problems(admin: str, workflow: str) -> list[str]:
    titles = re.findall(r"^test\('([^']*)'|tag: '(@\w+)'", admin, re.MULTILINE)
    seen = {tag for title in titles for part in title for tag in re.findall(r"@\w+", part)}
    problems = [f"tag {tag} is not on any test of admin.spec.ts" for tag in DRIFT_TAGS if tag not in seen]
    invert = re.search(r'npx playwright test --grep-invert "([^"]*)"', workflow)
    if invert is None:
        problems.append("deploy-harp.yml has no main Playwright step with --grep-invert")
    elif set(invert.group(1).split("|")) != set(DRIFT_TAGS):
        problems.append(f"the main step leaves out {invert.group(1)}, not the drift tags")
    return problems


def php_cases(name: str) -> list[str]:
    return re.findall(r"^\s*case \w+ = '([a-z_]+)';", (MODEL / name).read_text(encoding="utf-8"), re.MULTILINE)


def ts_list(helpers: str, name: str) -> list[str]:
    match = re.search(rf"export const {name} = \[(.*?)\] as const;", helpers, re.DOTALL)
    return re.findall(r"'([a-z_]+)'", match.group(1)) if match else []


def closed_list_problems(helpers: str) -> list[str]:
    problems = []
    for ts_name, php_file in (("STATUSES", "Status.php"), ("STAGES", "Stage.php"), ("REASONS", "Reason.php")):
        if ts_list(helpers, ts_name) != php_cases(php_file):
            problems.append(f"{ts_name} in helpers.ts differs from php/lib/Model/{php_file}")
    return problems


# render_timeout only arises in the soffice step (DOCX/ODT), so its forged state runs on
# the DOCX fixture; every other failure reason stays on the PDF (owner 29.11.2026).
FAILURE_FILES_WANTED = {"render_timeout": "DOCX"}


def failure_file_problems(spec: str, helpers: str) -> list[str]:
    problems = []
    match = re.search(r"const FAILURE_FILES\b[^=]*=\s*\{(.*?)\}", spec, re.DOTALL)
    if match is None:
        problems.append("review.spec.ts has no FAILURE_FILES")
    else:
        pairs = dict(re.findall(r"(\w+)\s*:\s*(\w+)", match.group(1)))
        if pairs != FAILURE_FILES_WANTED:
            problems.append(f"FAILURE_FILES is {pairs}, expected {FAILURE_FILES_WANTED}")
    if not re.search(r"baseJob\(who, testInfo, ", spec):
        problems.append("review.spec.ts does not pass the file to baseJob")
    if "export const DOCX = 'Antrag.docx'" not in helpers:
        problems.append("helpers.ts DOCX is not 'Antrag.docx'")
    if not re.search(r"export async function baseJob\([^)]*name: string = PDF", helpers):
        problems.append("helpers.ts baseJob takes no file name defaulting to PDF")
    return problems


# The card of the review page has a text paragraph and a link paragraph with the same
# class, so the French render_timeout check scopes to the one with "PDF" and counts it
# before any text assertion (HaRP run 46244508319: strict mode violation, 2 failures).
RENDER_TIMEOUT_FR_GUARD = "shot.state === 'fehlgeschlagen-render_timeout' && language(testInfo) === 'fr'"
# U+2011 NON-BREAKING HYPHEN, written as the literal character like in the spec.
NB_HYPHEN = "‑"  # noqa: RUF001
RENDER_TIMEOUT_FR_TEXTS = (f"Enregistrez{NB_HYPHEN}le", f"téléversez{NB_HYPHEN}le")


def guarded_block(spec: str, guard: str) -> str | None:
    start = spec.find(guard)
    if start == -1:
        return None
    opening = spec.find("{", start + len(guard))
    if opening == -1:
        return None
    depth = 0
    for index in range(opening, len(spec)):
        if spec[index] == "{":
            depth += 1
        elif spec[index] == "}":
            depth -= 1
            if depth == 0:
                return spec[opening + 1 : index]
    return None


def render_timeout_fr_check_problems(spec: str) -> list[str]:
    block = guarded_block(spec, RENDER_TIMEOUT_FR_GUARD)
    if block is None:
        return ["review.spec.ts has no French render_timeout check"]
    problems = []
    if not re.search(r"\.pii-note__text'\)[^;]*\.filter\(\{ hasText: 'PDF' \}\)", block):
        problems.append("the .pii-note__text locator is not scoped to the paragraph with PDF")
    count = block.find("toHaveCount(1)")
    first_text = block.find("toContainText(")
    if count == -1 or (first_text != -1 and count > first_text):
        problems.append("no toHaveCount(1) before the first toContainText")
    for text in RENDER_TIMEOUT_FR_TEXTS:
        if f"expect(note).toContainText('{text}')" not in block:
            problems.append(f"no toContainText('{text}') with U+2011")
    if "expect(note).not.toContainText('z-le')" not in block:
        problems.append("no not.toContainText('z-le')")
    return problems


# The refusals of the pre-check that are forged (wrong_type stays a real run), and the
# failure words with a card of their own; together the keys of REFUSAL_TEXTS.
REFUSAL_WANTED = (
    "encrypted_pdf",
    "encrypted_document",
    "damaged",
    "too_large",
    "too_many_pages",
    "unsafe_content",
    "unsupported_format",
    "protection_missing",
)
OWN_CARD_FAILURES = ("protection_broken", "index_failed", "storage_full", "not_readable")
CATALOGUE_FILES = ("de_DE.json", "fr.json", "de.json")
TITLE_ASSERTION = "await expect(page.locator(`${STATE} .pii-note__title`)).toHaveText(translated(testInfo, title));"
REMEDY_ASSERTION = (
    "await expect(page.locator(`${STATE} .pii-note__text`).first()).toHaveText(translated(testInfo, remedy));"
)
HINT_STATES = {
    "bereit-makros-entfernt": "expectOneHint(MACROS_NOTE, OWNER_PROTECTION_NOTE)",
    "bereit-besitzerschutz-entfaellt": "expectOneHint(OWNER_PROTECTION_NOTE, MACROS_NOTE)",
}
QUOTED = r"'((?:[^'\\]|\\.)*)'"


def function_body(spec: str, name: str) -> str | None:
    """The text of a top-level TypeScript function, from its name to the closing brace in column 0."""
    match = re.search(rf"^function {name}\(.*?^\}}$", spec, re.MULTILINE | re.DOTALL)
    return match.group(0) if match else None


def refusal_pairs(spec: str) -> dict[str, tuple[str, str]] | None:
    match = re.search(r"const REFUSAL_TEXTS\b[^=]*=\s*\{(.*?)^\};", spec, re.DOTALL | re.MULTILINE)
    if match is None:
        return None
    entries = re.findall(rf"^\t(\w+): \[\s*{QUOTED},\s*{QUOTED},?\s*\]", match.group(1), re.MULTILINE)
    keys = re.findall(r"^\t(\w+):", match.group(1), re.MULTILINE)
    pairs = {key: (title, remedy) for key, title, remedy in entries}
    # A key whose value is not two plain strings has no pair: it counts as missing.
    return {key: pairs[key] for key in keys if key in pairs}


def vue_pairs(vue: str) -> dict[str, tuple[str, str]]:
    found = re.findall(
        rf"case '([a-z_]+)':\s*return \[t\('pii_redaction', {QUOTED}\), t\('pii_redaction', {QUOTED}\)\]", vue
    )
    return {reason: (title, remedy) for reason, title, remedy in found}


def refusal_text_problems(spec: str, vue: str, catalogues: dict[str, dict[str, str]]) -> list[str]:
    problems = []
    listed = re.search(r"const REFUSAL_REASONS = \[(.*?)\] as const;", spec, re.DOTALL)
    reasons = re.findall(r"'([a-z_]+)'", listed.group(1)) if listed else []
    if sorted(reasons) != sorted(REFUSAL_WANTED):
        problems.append(f"REFUSAL_REASONS is {reasons}, expected {list(REFUSAL_WANTED)}")
    pairs = refusal_pairs(spec)
    if pairs is None:
        return [*problems, "review.spec.ts has no REFUSAL_TEXTS"]
    wanted = set(reasons) | set(OWN_CARD_FAILURES)
    problems += [f"REFUSAL_TEXTS has no pair for {reason}" for reason in sorted(wanted - set(pairs))]
    problems += [f"REFUSAL_TEXTS holds {reason}, which is no forged refusal" for reason in sorted(set(pairs) - wanted)]
    shown = vue_pairs(vue)
    for reason, pair in sorted(pairs.items()):
        if shown.get(reason) != pair:
            problems.append(f"REFUSAL_TEXTS[{reason}] differs from failure() in ReviewPlaceholder.vue")
        for name, catalogue in catalogues.items():
            problems += [f"{name} has no translation of {text!r}" for text in pair if not catalogue.get(text)]
    body = function_body(spec, "expectRefusalText") or ""
    if TITLE_ASSERTION not in body:
        problems.append("expectRefusalText does not assert the title through translated()")
    if REMEDY_ASSERTION not in body:
        problems.append("expectRefusalText does not assert the remedy through translated()")
    if "check: expectRefusalText(reason)," not in spec:
        problems.append("the refusal states do not check their text")
    if "check: reason in REFUSAL_TEXTS ? expectRefusalText(reason) : expectCardText," not in spec:
        problems.append("protection_broken does not check its text")
    for state, check in HINT_STATES.items():
        block = re.search(rf"state: '{state}',[^}}]*\}},\s*check: ([^\n]*),\n", spec)
        if block is None or block.group(1) != check:
            problems.append(f"state {state} does not check its hint with {check}")
    hint = function_body(spec, "expectOneHint") or ""
    for needle in (
        "const sentence = translated(testInfo, shown);",
        "toHaveText(sentence)",
        "translated(testInfo, absent)",
    ):
        if needle not in hint:
            problems.append(f"expectOneHint lacks {needle}")
    return problems


def translated_problems(texts: dict[str, str]) -> list[str]:
    """translated() is defined once, in helpers.ts; every spec that uses it imports it."""
    problems = []
    defined = [name for name, text in texts.items() for _ in re.finditer(r"\bfunction translated\b", text)]
    if defined != ["helpers.ts"]:
        problems.append(f"function translated is defined in {defined}, expected once in helpers.ts")
    elif "export function translated(" not in texts["helpers.ts"]:
        problems.append("helpers.ts does not export translated")
    for name, text in texts.items():
        if name == "helpers.ts" or "translated(" not in text:
            continue
        imported = re.search(r"^import \{([^}]*)\} from './helpers';", text, re.MULTILINE)
        if imported is None or not re.search(r"^\ttranslated,$", imported.group(1), re.MULTILINE):
            problems.append(f"{name} uses translated() without importing it from helpers")
    return problems


# -- plan 03-16: hint words, their labels and the index stages ----------------

HINT_STATES_03 = (
    "hinweise-liste",
    "hinweise-sprung",
    "hinweise-kenntnisnahme",
    "hinweise-gesperrt-409",
    "hinweise-alle-woerter",
)
ALL_WORDS_START = "await forgeState(page, jobId, hintsForged(ALL_WORDS));"
ALL_WORDS_SHOT = "await hintShot(page, testInfo, 'hinweise-alle-woerter');"
ALL_WORDS_NEEDLES = (
    "await expect(kinds).toHaveCount(HINT_TYPES.length);",
    "for (const [index, word] of HINT_TYPES.entries()) {",
    "await expect(kinds.nth(index)).toHaveText(translated(testInfo, HINT_LABELS[word]));",
    "await expectHintRows(page, testInfo, ALL_WORDS);",
)
ALL_WORDS_LIST = "const ALL_WORDS: ForgedHint[] = HINT_TYPES.map("
FORGED_HINT_FIELDS = ("hints: forged.hints ?? [],", "hintsAcknowledged: forged.hintsAcknowledged ?? false,")


def backend_hint_words() -> list[str]:
    return [word.value for word in HintType]


def spec_hint_labels(spec: str) -> list[tuple[str, str]] | None:
    """The pairs of HINT_LABELS in review.spec.ts, in order, or None without the table."""
    match = re.search(r"const HINT_LABELS\b[^=]*=\s*\{(.*?)^\};", spec, re.DOTALL | re.MULTILINE)
    if match is None:
        return None
    return re.findall(rf"^\t(\w+): {QUOTED},$", match.group(1), re.MULTILINE)


def vue_hint_labels(hint_words: str) -> dict[str, str]:
    return dict(re.findall(rf"^\t\t(\w+): t\('pii_redaction', {QUOTED}\),$", hint_words, re.MULTILINE))


def hint_word_problems(helpers: str, spec: str, hint_words: str, catalogues: dict[str, dict[str, str]]) -> list[str]:
    problems = []
    words = backend_hint_words()
    if ts_list(helpers, "HINT_TYPES") != words:
        problems.append("HINT_TYPES in helpers.ts differs from HintType of index/model.py")
    if not re.search(r"inList\(HINT_TYPES, hint\.type, 'hint word'\);", helpers):
        problems.append("a forged hint is not checked against HINT_TYPES")
    if "checkHints(forged.hints, forged.status);" not in helpers:
        problems.append("checkForged does not check the hints")
    problems += [f"forgeState does not carry {field}" for field in FORGED_HINT_FIELDS if field not in helpers]
    pairs = spec_hint_labels(spec)
    if pairs is None:
        return [*problems, "review.spec.ts has no HINT_LABELS"]
    if [word for word, _ in pairs] != words:
        problems.append("HINT_LABELS does not name every word of HintType once, in its order")
    shown = vue_hint_labels(hint_words)
    for word, label in pairs:
        if shown.get(word) != label:
            problems.append(f"HINT_LABELS[{word}] differs from hintLabel() in hintWords.ts")
        problems += [
            f"{name} has no translation of {label!r}" for name, table in catalogues.items() if not table.get(label)
        ]
    if ALL_WORDS_LIST not in spec:
        problems.append("ALL_WORDS is not built from HINT_TYPES")
    start = spec.find(ALL_WORDS_START)
    end = spec.find(ALL_WORDS_SHOT)
    block = spec[start:end] if -1 < start < end else ""
    if not block:
        problems.append("the state hinweise-alle-woerter is not forged from ALL_WORDS before its picture")
    problems += [f"hinweise-alle-woerter lacks {needle}" for needle in ALL_WORDS_NEEDLES if needle not in block]
    return problems


def stage_text_problems(spec: str, vue: str) -> list[str]:
    """STAGE_TEXTS of the spec holds the line of each index stage as line() in the Vue shows it."""
    problems = []
    for stage in ("indexing", "reading_images"):
        listed = re.search(rf"^\t{stage}: \[{QUOTED}, {QUOTED}\],$", spec, re.MULTILINE)
        shown = re.search(
            rf"case '{stage}':\s*return \{{ title: t\('pii_redaction', {QUOTED}\), "
            rf"text: t\('pii_redaction', {QUOTED}\) \}}",
            vue,
        )
        if listed is None or shown is None or listed.groups() != shown.groups():
            problems.append(f"STAGE_TEXTS[{stage}] differs from line() in ReviewPlaceholder.vue")
        if f"await expectStageLine(page, testInfo, STAGE_TEXTS.{stage});" not in spec:
            problems.append(f"the state lauf-{stage} does not check its line")
    return problems


LIMIT_REASON = "too_many_conversions"


def toast_sentence(start_toast: str, reason: str | None) -> str | None:
    """The sentence refusal() in startToast.ts shows for a reason, or for the default branch."""
    head = rf"case '{reason}':" if reason else r"default:"
    match = re.search(rf"{head}(?:\s*//[^\n]*)*\s*return \[t\('pii_redaction', {QUOTED}\)", start_toast)
    return match.group(1) if match else None


def limit_toast_problems(spec: str, start_toast: str) -> list[str]:
    problems = []
    limit = toast_sentence(start_toast, LIMIT_REASON)
    general = toast_sentence(start_toast, None)
    if limit is None or general is None:
        return ["startToast.ts has no sentence for too_many_conversions or no default sentence"]
    if (
        f"body: {{ reason: '{LIMIT_REASON}' }}" not in spec
        or "state: 'toast-wiederholungsgrenze', status: 429" not in spec
    ):
        problems.append("the limit toast is not forged as a 429 with too_many_conversions")
    if not re.search(
        rf"expect\(shown\)\.toContainText\(\s*translated\(\s*testInfo,\s*'{re.escape(limit)}',?\s*\)", spec
    ):
        problems.append("the limit toast does not assert its sentence through translated()")
    expected_absent = f"expect(shown).not.toContainText(translated(testInfo, '{general}'))"
    if expected_absent not in spec:
        problems.append("the limit toast does not assert the absence of the general sentence")
    if spec.count(f"'{general}'") > 1:
        problems.append("the general sentence stands in fileaction.spec.ts outside the counter check")
    return problems


def frame_problems(config: str, workflow: str) -> list[str]:
    frame = re.search(r"\bglobalTimeout: (\d+) \* 60_000,", config)
    ceiling = re.search(r"^  deploy-harp:\n(?:    .*\n|\s*\n)*?    timeout-minutes: (\d+)$", workflow, re.MULTILINE)
    if frame is None or ceiling is None:
        return ["globalTimeout or the timeout-minutes of the deploy-harp job not found"]
    if int(frame.group(1)) >= int(ceiling.group(1)):
        return [f"globalTimeout {frame.group(1)} min does not stay under the job ceiling of {ceiling.group(1)} min"]
    return []


def catalogues() -> dict[str, dict[str, str]]:
    return {
        name: json.loads((L10N / name).read_text(encoding="utf-8")).get("translations", {}) for name in CATALOGUE_FILES
    }


def hygiene_problems(texts: dict[str, str]) -> list[str]:
    problems = []
    for name, text in texts.items():
        if "waitForTimeout" in text:
            problems.append(f"{name} waits a fixed time")
        if re.search(r"\b(test|describe)\.only\(", text):
            problems.append(f"{name} narrows the run with .only")
    return problems


# -- the suite as it is -----------------------------------------------------------------


def test_the_config_names_the_twelve_projects() -> None:
    assert project_problems(read("playwright.config.ts")) == []


def test_playwright_is_pinned_exactly() -> None:
    assert pin_problems(read("package.json"), read("package-lock.json")) == []


def test_every_surface_and_state_of_the_grid_has_a_picture() -> None:
    assert grid_problems(specs()) == []


def test_the_drift_tags_are_there_and_left_out_of_the_main_run() -> None:
    assert tag_problems(read("admin.spec.ts"), DEPLOY.read_text(encoding="utf-8")) == []


def test_the_forged_values_come_from_the_closed_lists_of_the_server() -> None:
    assert closed_list_problems(read("helpers.ts")) == []
    # Positive control: the PHP enums were read at all.
    assert "review" in php_cases("Status.php")
    assert "render_failed" in php_cases("Reason.php")


def test_the_render_timeout_state_runs_on_a_docx() -> None:
    assert failure_file_problems(read("review.spec.ts"), read("helpers.ts")) == []


def test_the_french_render_timeout_check_selects_one_paragraph() -> None:
    assert render_timeout_fr_check_problems(read("review.spec.ts")) == []


def test_no_fixed_waits_and_no_only() -> None:
    assert hygiene_problems({**specs(), "helpers.ts": read("helpers.ts")}) == []


def test_every_forged_refusal_asserts_its_sentences() -> None:
    vue = VUE_REVIEW.read_text(encoding="utf-8")
    assert refusal_text_problems(read("review.spec.ts"), vue, catalogues()) == []
    # Positive control: the pairs were read at all, from the spec and from the Vue.
    pairs = refusal_pairs(read("review.spec.ts"))
    assert pairs is not None
    assert len(pairs) == len(REFUSAL_WANTED) + len(OWN_CARD_FAILURES)
    assert vue_pairs(vue)["wrong_type"][0] == "The content does not match the file type"


def test_translated_is_defined_once_and_imported() -> None:
    assert translated_problems({**specs(), "helpers.ts": read("helpers.ts")}) == []


def test_the_hint_words_labels_and_index_stages_hold() -> None:
    helpers = read("helpers.ts")
    spec = read("review.spec.ts")
    assert hint_word_problems(helpers, spec, HINT_WORDS_TS.read_text(encoding="utf-8"), catalogues()) == []
    assert stage_text_problems(spec, VUE_REVIEW.read_text(encoding="utf-8")) == []
    # Positive control, counted: 26 words in all four places, 5 hint states.
    assert len(backend_hint_words()) == 26
    assert len(ts_list(helpers, "HINT_TYPES")) == 26
    assert len(spec_hint_labels(spec) or []) == 26
    assert len(vue_hint_labels(HINT_WORDS_TS.read_text(encoding="utf-8"))) == 26
    assert all(f"'{state}'" in spec for state in HINT_STATES_03)


def test_the_limit_toast_asserts_its_sentence_and_not_the_general_one() -> None:
    start_toast = START_TOAST.read_text(encoding="utf-8")
    assert limit_toast_problems(read("fileaction.spec.ts"), start_toast) == []
    # Positive control: both sentences were read from startToast.ts.
    assert (toast_sentence(start_toast, LIMIT_REASON) or "").startswith("Several of your documents")
    assert toast_sentence(start_toast, None) == "The analysis could not start. Try again later."


def test_the_global_timeout_stays_under_the_job_ceiling() -> None:
    assert frame_problems(read("playwright.config.ts"), DEPLOY.read_text(encoding="utf-8")) == []
    assert "globalTimeout: 90 * 60_000," in read("playwright.config.ts")


def test_every_spec_writes_pictures_through_the_one_helper() -> None:
    for name, text in specs().items():
        assert "page.screenshot(" not in text, name
    assert "__${surface}__${state}.png" in read("helpers.ts")


# -- self tests: each check complains about a broken copy -----------------------------


def test_self_project_check_finds_a_removed_project() -> None:
    config = read("playwright.config.ts")
    broken = re.sub(r"^.*name: 'fr-w1280-dark'.*\n", "", config, flags=re.MULTILINE)
    assert broken != config
    problems = project_problems(broken)
    assert "project fr-w1280-dark is missing" in problems
    assert "11 projects instead of 12" in problems


def test_self_project_check_finds_a_second_worker() -> None:
    assert "more than one worker" in project_problems(read("playwright.config.ts").replace("workers: 1", "workers: 2"))


def test_self_pin_check_finds_a_range() -> None:
    package = read("package.json").replace(
        f'"@playwright/test": "{PLAYWRIGHT_VERSION}"', f'"@playwright/test": "^{PLAYWRIGHT_VERSION}"'
    )
    assert pin_problems(package, read("package-lock.json")) != []


def test_self_grid_check_finds_a_missing_surface_and_state() -> None:
    texts = specs()
    texts["notification.spec.ts"] = texts["notification.spec.ts"].replace(
        "screenshot(page, 'benachrichtigung',", "noShot(page, 'x',"
    )
    texts["review.spec.ts"] = texts["review.spec.ts"].replace("'nicht-verfuegbar-acl'", "'x'")
    problems = grid_problems(texts)
    assert "surface benachrichtigung has no screenshot() in notification.spec.ts" in problems
    assert "state pruefseite/nicht-verfuegbar-acl is missing in review.spec.ts" in problems


def test_self_tag_check_finds_a_missing_tag_and_a_wrong_invert() -> None:
    admin = read("admin.spec.ts").replace("tag: '@noappapi'", "tag: ''")
    workflow = DEPLOY.read_text(encoding="utf-8").replace('|@noappapi"', '"')
    problems = tag_problems(admin, workflow)
    assert "tag @noappapi is not on any test of admin.spec.ts" in problems
    assert any(problem.startswith("the main step leaves out") for problem in problems)


def test_self_closed_list_check_finds_an_extra_value() -> None:
    helpers = read("helpers.ts").replace("\t'confirm',\n] as const;", "\t'confirm',\n\t'invented',\n] as const;")
    assert closed_list_problems(helpers) == ["STATUSES in helpers.ts differs from php/lib/Model/Status.php"]


def test_self_failure_file_check_finds_a_pdf_and_a_second_reason() -> None:
    helpers = (
        "export const DOCX = 'Antrag.docx';\n"
        "export async function baseJob(who: User, testInfo: TestInfo, name: string = PDF): Promise<number> {"
    )
    good = "const FAILURE_FILES: Partial<Record<R, string>> = { render_timeout: DOCX };\nbaseJob(who, testInfo, file)"
    assert failure_file_problems(good, helpers) == []
    assert failure_file_problems(good.replace("render_timeout: DOCX", "render_timeout: PDF"), helpers) == [
        "FAILURE_FILES is {'render_timeout': 'PDF'}, expected {'render_timeout': 'DOCX'}"
    ]
    assert failure_file_problems(good.replace("DOCX }", "DOCX, render_failed: DOCX }"), helpers) == [
        "FAILURE_FILES is {'render_timeout': 'DOCX', 'render_failed': 'DOCX'}, expected {'render_timeout': 'DOCX'}"
    ]
    assert failure_file_problems("baseJob(who, testInfo);", helpers) == [
        "review.spec.ts has no FAILURE_FILES",
        "review.spec.ts does not pass the file to baseJob",
    ]
    assert failure_file_problems(good, helpers.replace("'Antrag.docx'", "'Other.docx'")) == [
        "helpers.ts DOCX is not 'Antrag.docx'"
    ]
    assert failure_file_problems(good, helpers.replace(", name: string = PDF", "")) == [
        "helpers.ts baseJob takes no file name defaulting to PDF"
    ]


def test_self_render_timeout_fr_check_finds_the_strict_mode_form() -> None:
    guard = f"if ({RENDER_TIMEOUT_FR_GUARD}) {{\n"
    good = (
        guard + "const note = page.locator('#pii-review .pii-note__text').filter({ visible: true })"
        ".filter({ hasText: 'PDF' });\n"
        "await expect(note).toHaveCount(1);\n"
        f"await expect(note).toContainText('Enregistrez{NB_HYPHEN}le');\n"
        f"await expect(note).toContainText('téléversez{NB_HYPHEN}le');\n"
        "await expect(note).not.toContainText('z-le');\n"
        "}\nawait expectNoCanary(page);\n"
    )
    assert render_timeout_fr_check_problems(good) == []
    # The form that failed in HaRP run 46244508319.
    failing = (
        guard + "const note = page.locator('#pii-review .pii-note__text').filter({ visible: true });\n"
        f"await expect(note).toContainText('{NB_HYPHEN}');\n"
        "await expect(note).not.toContainText('z-le');\n"
        "}\n"
    )
    assert render_timeout_fr_check_problems(failing) == [
        "the .pii-note__text locator is not scoped to the paragraph with PDF",
        "no toHaveCount(1) before the first toContainText",
        f"no toContainText('Enregistrez{NB_HYPHEN}le') with U+2011",
        f"no toContainText('téléversez{NB_HYPHEN}le') with U+2011",
    ]
    late_count = good.replace("await expect(note).toHaveCount(1);\n", "").replace(
        "await expect(note).not.toContainText('z-le');\n",
        "await expect(note).not.toContainText('z-le');\nawait expect(note).toHaveCount(1);\n",
    )
    assert render_timeout_fr_check_problems(late_count) == ["no toHaveCount(1) before the first toContainText"]
    assert render_timeout_fr_check_problems(good.replace(f"Enregistrez{NB_HYPHEN}le", "Enregistrez-le")) == [
        f"no toContainText('Enregistrez{NB_HYPHEN}le') with U+2011"
    ]
    assert render_timeout_fr_check_problems(good.replace("await expect(note).not.toContainText('z-le');\n", "")) == [
        "no not.toContainText('z-le')"
    ]
    # Code after the block does not count for it.
    outside = good.replace(
        "await expect(note).not.toContainText('z-le');\n}", "}\nawait expect(note).not.toContainText('z-le');\n"
    )
    assert render_timeout_fr_check_problems(outside) == ["no not.toContainText('z-le')"]
    assert render_timeout_fr_check_problems("await expectNoCanary(page);") == [
        "review.spec.ts has no French render_timeout check"
    ]


def test_self_refusal_text_check_finds_a_cut_table() -> None:
    spec = read("review.spec.ts")
    vue = VUE_REVIEW.read_text(encoding="utf-8")
    table = catalogues()
    cut = re.sub(r"^\tprotection_broken: \[.*?^\t\],\n", "", spec, flags=re.MULTILINE | re.DOTALL)
    assert cut != spec
    assert refusal_text_problems(cut, vue, table) == ["REFUSAL_TEXTS has no pair for protection_broken"]
    short_list = spec.replace("\t'too_large',\n", "", 1)
    assert short_list != spec
    assert refusal_text_problems(short_list, vue, table) == [
        f"REFUSAL_REASONS is {[r for r in REFUSAL_WANTED if r != 'too_large']}, expected {list(REFUSAL_WANTED)}",
        "REFUSAL_TEXTS holds too_large, which is no forged refusal",
    ]
    reworded = spec.replace("'The file is damaged'", "'The file is broken'")
    assert refusal_text_problems(reworded, vue, table) == [
        "REFUSAL_TEXTS[damaged] differs from failure() in ReviewPlaceholder.vue",
        "de_DE.json has no translation of 'The file is broken'",
        "fr.json has no translation of 'The file is broken'",
        "de.json has no translation of 'The file is broken'",
    ]
    no_title = spec.replace(TITLE_ASSERTION, "await expectCardText(page);")
    assert refusal_text_problems(no_title, vue, table) == [
        "expectRefusalText does not assert the title through translated()"
    ]
    only_colour = spec.replace("check: expectRefusalText(reason),", "check: expectCardText,")
    assert refusal_text_problems(only_colour, vue, table) == ["the refusal states do not check their text"]
    swapped = spec.replace(HINT_STATES["bereit-besitzerschutz-entfaellt"], HINT_STATES["bereit-makros-entfernt"])
    assert refusal_text_problems(swapped, vue, table) == [
        "state bereit-besitzerschutz-entfaellt does not check its hint with "
        + HINT_STATES["bereit-besitzerschutz-entfaellt"]
    ]
    no_absent = spec.replace("translated(testInfo, absent)", "absent")
    assert refusal_text_problems(no_absent, vue, table) == ["expectOneHint lacks translated(testInfo, absent)"]


def test_self_grid_check_finds_a_missing_hint_state_and_index_failed() -> None:
    texts = specs()
    spec = texts["review.spec.ts"]
    texts["review.spec.ts"] = spec.replace("'hinweise-sprung'", "'x'").replace("\t'index_failed',\n", "")
    assert texts["review.spec.ts"] != spec
    problems = grid_problems(texts)
    assert "state pruefseite/hinweise-sprung is missing in review.spec.ts" in problems
    assert "state pruefseite/lauf-indexing is missing in review.spec.ts" not in problems
    # index_failed still stands in REFUSAL_TEXTS, so only the list entry went.
    assert "index_failed is missing in review.spec.ts" not in problems
    no_reason = {**texts, "review.spec.ts": texts["review.spec.ts"].replace("index_failed", "x")}
    assert "index_failed is missing in review.spec.ts" in grid_problems(no_reason)


def test_self_hint_word_check_finds_a_cut_list_and_a_missing_word() -> None:
    helpers = read("helpers.ts")
    spec = read("review.spec.ts")
    hint_words = HINT_WORDS_TS.read_text(encoding="utf-8")
    table = catalogues()
    short = helpers.replace("\t'ocr_low_resolution',\n] as const;", "] as const;")
    assert short != helpers
    assert hint_word_problems(short, spec, hint_words, table) == [
        "HINT_TYPES in helpers.ts differs from HintType of index/model.py"
    ]
    unchecked = helpers.replace("inList(HINT_TYPES, hint.type, 'hint word');", "")
    assert hint_word_problems(unchecked, spec, hint_words, table) == ["a forged hint is not checked against HINT_TYPES"]
    dropped = helpers.replace("hintsAcknowledged: forged.hintsAcknowledged ?? false,", "")
    assert hint_word_problems(dropped, spec, hint_words, table) == [
        "forgeState does not carry hintsAcknowledged: forged.hintsAcknowledged ?? false,"
    ]
    cut = re.sub(r"^\tfield_code: '[^']*',\n", "", spec, flags=re.MULTILINE)
    assert cut != spec
    assert hint_word_problems(helpers, cut, hint_words, table) == [
        "HINT_LABELS does not name every word of HintType once, in its order"
    ]
    reworded = spec.replace("\tbookmarks: 'Bookmarks',", "\tbookmarks: 'Bookmark list',")
    assert reworded != spec
    assert hint_word_problems(helpers, reworded, hint_words, table) == [
        "HINT_LABELS[bookmarks] differs from hintLabel() in hintWords.ts",
        "de_DE.json has no translation of 'Bookmark list'",
        "fr.json has no translation of 'Bookmark list'",
        "de.json has no translation of 'Bookmark list'",
    ]
    no_loop = spec.replace(ALL_WORDS_NEEDLES[2], "")
    assert hint_word_problems(helpers, no_loop, hint_words, table) == [
        f"hinweise-alle-woerter lacks {ALL_WORDS_NEEDLES[2]}"
    ]
    no_state = spec.replace(ALL_WORDS_SHOT, "")
    assert "the state hinweise-alle-woerter is not forged from ALL_WORDS before its picture" in hint_word_problems(
        helpers, no_state, hint_words, table
    )
    missing_key = {name: {k: v for k, v in entries.items() if k != "Field codes"} for name, entries in table.items()}
    assert hint_word_problems(helpers, spec, hint_words, missing_key) == [
        "de_DE.json has no translation of 'Field codes'",
        "fr.json has no translation of 'Field codes'",
        "de.json has no translation of 'Field codes'",
    ]


def test_self_stage_text_check_finds_a_reworded_line_and_a_missing_check() -> None:
    spec = read("review.spec.ts")
    vue = VUE_REVIEW.read_text(encoding="utf-8")
    reworded = spec.replace("'Pages with images take longer.'", "'Pages with images take a while.'")
    assert reworded != spec
    assert stage_text_problems(reworded, vue) == [
        "STAGE_TEXTS[reading_images] differs from line() in ReviewPlaceholder.vue"
    ]
    unchecked = spec.replace("await expectStageLine(page, testInfo, STAGE_TEXTS.indexing);", "")
    assert stage_text_problems(unchecked, vue) == ["the state lauf-indexing does not check its line"]


def test_self_translated_check_finds_a_second_definition_and_a_missing_import() -> None:
    texts = {**specs(), "helpers.ts": read("helpers.ts")}
    doubled = {**texts, "fileaction.spec.ts": texts["fileaction.spec.ts"] + "\nfunction translated(a, b) {}\n"}
    assert (
        "function translated is defined in ['fileaction.spec.ts', 'helpers.ts'], expected once in helpers.ts"
        in translated_problems(doubled)
    )
    unimported = {**texts, "review.spec.ts": texts["review.spec.ts"].replace("\ttranslated,\n", "", 1)}
    assert unimported["review.spec.ts"] != texts["review.spec.ts"]
    assert translated_problems(unimported) == ["review.spec.ts uses translated() without importing it from helpers"]
    private = {
        **texts,
        "helpers.ts": texts["helpers.ts"].replace("export function translated(", "function translated("),
    }
    assert translated_problems(private) == ["helpers.ts does not export translated"]


def test_self_limit_toast_check_finds_a_kind_only_case() -> None:
    spec = read("fileaction.spec.ts")
    start_toast = START_TOAST.read_text(encoding="utf-8")
    general = toast_sentence(start_toast, None)
    absent = f"await expect(shown).not.toContainText(translated(testInfo, '{general}'));"
    assert absent in spec
    assert limit_toast_problems(spec.replace(absent, ""), start_toast) == [
        "the limit toast does not assert the absence of the general sentence"
    ]
    # The general sentence as an expectation: the form that passes on the fallback toast.
    expected_general = spec.replace(absent, f"await expect(shown).toContainText('{general}');")
    assert limit_toast_problems(expected_general, start_toast) == [
        "the limit toast does not assert the absence of the general sentence"
    ]
    reworded = spec.replace("did not finish in time. Wait", "did not finish. Wait", 1)
    assert limit_toast_problems(reworded, start_toast) == [
        "the limit toast does not assert its sentence through translated()"
    ]
    assert limit_toast_problems(spec.replace("status: 429", "status: 500", 1), start_toast) == [
        "the limit toast is not forged as a 429 with too_many_conversions"
    ]
    doubled = spec + f"\nconst x = '{general}';\n"
    assert limit_toast_problems(doubled, start_toast) == [
        "the general sentence stands in fileaction.spec.ts outside the counter check"
    ]


def test_self_frame_check_finds_a_frame_over_the_ceiling() -> None:
    config = read("playwright.config.ts")
    workflow = DEPLOY.read_text(encoding="utf-8")
    assert frame_problems(config.replace("globalTimeout: 90 *", "globalTimeout: 120 *"), workflow) == [
        "globalTimeout 120 min does not stay under the job ceiling of 120 min"
    ]
    assert frame_problems(config.replace("globalTimeout:", "global:"), workflow) == [
        "globalTimeout or the timeout-minutes of the deploy-harp job not found"
    ]


def test_self_hygiene_check_finds_a_fixed_wait_and_only() -> None:
    problems = hygiene_problems({"x.spec.ts": "await page.waitForTimeout(500);\ntest.only('a', () => {});"})
    assert problems == ["x.spec.ts waits a fixed time", "x.spec.ts narrows the run with .only"]


def test_self_specs_are_found() -> None:
    assert set(specs()) == {"admin.spec.ts", "fileaction.spec.ts", "notification.spec.ts", "review.spec.ts"}
    assert Path(SUITE / "helpers.ts").is_file()
