---
quick_id: 261129-daj
phase: quick-261129-daj
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - backend/tests/test_trilingual.py
  - backend/tests/test_playwright_contract.py
  - php/src/ReviewPlaceholder.vue
  - php/l10n/de.json
  - php/l10n/de.js
  - php/l10n/de_DE.json
  - php/l10n/de_DE.js
  - php/l10n/en.json
  - php/l10n/en.js
  - php/l10n/fr.json
  - php/l10n/fr.js
  - ci/playwright/helpers.ts
  - ci/playwright/review.spec.ts
  - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
  - .planning/STATE.md
  - .planning/quick/261129-daj-render-timeout-karte-text-docx-testfall-/PLAN.md
  - .planning/quick/261129-daj-render-timeout-karte-text-docx-testfall-/SUMMARY.md
autonomous: true
requirements: [QUICK-261129-daj]
date: 2026-11-29
must_haves:
  truths:
    - "The second line of the render_timeout card reads, in every catalogue (.json and .js): de and de_DE 'Als PDF speichern, hochladen und erneut prüfen.' (exactly as the owner approved), en 'Save it as PDF, upload it and check again.', fr 'Enregistrez‑le en PDF, téléversez‑le et relancez l'analyse.' (both hyphens U+2011)"
    - "The msgid in ReviewPlaceholder.vue case 'render_timeout' is 'Save it as PDF, upload it and check again.'; the old msgid 'Upload it as PDF and analyse that.' is in no catalogue, no Vue file and no test any more"
    - "The French render_timeout remedy has no ASCII hyphen-minus before a pronoun (le, la, les, ci, ...); a self test proves the check fires on 'Enregistrez-le'"
    - "The forged Playwright state fehlgeschlagen-render_timeout runs on a job of Antrag.docx (heading shows Antrag.docx); every other fehlgeschlagen-<reason> state and abgelaufen stay on Bescheid 2026-114.pdf"
    - "test_playwright_contract.py pins that render_timeout is the only failure reason mapped to a file other than PDF and that it maps to DOCX = 'Antrag.docx'"
    - "02-TEXTS.md row 'render_timeout A' carries the new four texts and the note 'Owner-Abnahme 29.11.2026'"
    - "All gates green: ruff check/format on . ../scripts ../ci, pyright latest 0 errors, vulture, full pytest 1917 passed (1913 + 4 new) and 77 skipped; php npm run typecheck and npm run build; ci/playwright npx tsc --noEmit -p tsconfig.json"
  artifacts:
    - path: "backend/tests/test_trilingual.py"
      provides: "new render_timeout texts, U+2011 pin and its self test"
      contains: "NB_HYPHEN"
    - path: "backend/tests/test_playwright_contract.py"
      provides: "contract: render_timeout state runs on the DOCX fixture"
      contains: "def failure_file_problems"
    - path: "ci/playwright/review.spec.ts"
      provides: "FAILURE_FILES map, per-file base job in the forged loop"
      contains: "FAILURE_FILES"
    - path: "ci/playwright/helpers.ts"
      provides: "baseJob with an optional fixture name"
      contains: "name: string = PDF"
    - path: "php/src/ReviewPlaceholder.vue"
      provides: "new msgid of the render_timeout remedy"
      contains: "Save it as PDF, upload it and check again."
  key_links:
    - from: "php/src/ReviewPlaceholder.vue"
      to: "php/l10n/{de,de_DE,en,fr}.{json,js}"
      via: "t('pii_redaction', msgid)"
      pattern: "Save it as PDF, upload it and check again\\."
    - from: "ci/playwright/review.spec.ts FORGED"
      to: "helpers.baseJob(who, testInfo, name)"
      via: "FAILURE_FILES[reason] ?? PDF"
      pattern: "render_timeout: DOCX"
---

# Plan

Owner acceptance 29.11.2026 of the render_timeout card (CI screenshots of run 46230000869, NC 35),
decision A, three changes:

1. The forged state fehlgeschlagen-render_timeout shows the heading "Bescheid 2026-114.pdf", but
   render_timeout only arises in the soffice step (DOCX/ODT, runner.py docstring lines 161 to 210)
   and the card tells the user to make a PDF. The state must run on a DOCX.
2. New second line (owner approved German, exact): "Als PDF speichern, hochladen und erneut prüfen."
3. The French line broke at the hyphen of "celui-ci" at 375 px; the new French text has two
   pronoun hyphens that must not break.

## Planner decisions

1. **Final wording.** Source string (msgid, English): "Save it as PDF, upload it and check again."
   (owner wording kept; "Save it as PDF" without article matches the existing render_failed line).
   de and de_DE: "Als PDF speichern, hochladen und erneut prüfen." (byte exact, real ü). fr:
   "Enregistrez‑le en PDF, téléversez‑le et relancez l'analyse." Two deviations from the
   owner draft, meaning unchanged: U+2011 in both hyphens (decision 2) and the ASCII apostrophe in
   "l'analyse" instead of U+2019, because php/l10n/fr.json uses only ASCII apostrophes (0 times
   U+2019, e.g. "d'origine"); SUMMARY.md names this so the owner can veto. The title line stays
   unchanged in all languages. No em or en dash.
2. **U+2011 (NON-BREAKING HYPHEN) written literally in fr.json and fr.js**, as U+00A0 already is
   (5 literal NBSP each, no \u escapes). Why it works in the browser: UAX #14 class GL, no line
   break before or after it in Chromium, Firefox and WebKit; it is in the fonts of the Nextcloud
   font stack (system-ui, Segoe UI, Roboto, Noto Sans, DejaVu Sans, SF), and a missing glyph falls
   back to another font, never to a break. Alternatives rejected: a nowrap span needs v-html or
   markup in the catalogue (XSS surface, translators edit markup); "-" plus U+2060 WORD JOINER
   works too but leaves an invisible character that copy and paste and screen readers carry and
   that no test of the repo knows. U+2011 is not U+2013/U+2014 and not in the EMOJI range of
   test_public_texts.py (U+2600 to U+27BF, U+1F000 to U+1FAFF, U+FE0F), so the dash gate stays green.
3. **Scope of the hyphen fix: the render_timeout line only** (owner item 3 names the new text).
   The other French values with a breakable pronoun hyphen (fr.json lines 35, 59, 63, 84, 110, 112,
   114, 116, 118, 120 at planning time: Rechargez-la, Enregistrez-le, celui-ci, Relancez-la,
   alignez-les, Ouvrez-le, enregistrez-le, Divisez-le) stay unchanged; the executor lists them
   from a fresh grep in SUMMARY.md as an open owner question (apply U+2011 to all in a later quick).
4. **Fixture: the existing Antrag.docx** (ci/make_fixtures.py DOCX_NAME, helpers.ts DOCX, already
   uploaded and converted by the real-run test "Prüfseite bereit mit Seite 1 für PDF, DOCX und
   ODT"). No new fixture, no change to ci/seed.sh or ci/make_fixtures.py.
5. **Check of every fehlgeschlagen-<reason> state for a reason/format mismatch (forged states run
   on baseJob = PDF):** render_failed: arises in render for PDFs too (runner.py: "In render every
   failure stays render_failed"), "save it as PDF" again is a valid remedy for a damaged PDF, no
   mismatch, stays PDF. out_of_memory, repeatedly_stuck, backend_state_lost, target_not_writable,
   check_error and abgelaufen: format neutral, stay PDF. render_timeout: mismatch, moves to DOCX.
   notification.spec.ts uses real reasons on PDFs (damaged, target_not_writable), consistent.
   SUMMARY.md carries this list.
6. **Base job per file without touching the PDF base.** helpers.baseJob today wipes the folder
   pw-base-<user> with davFreshFolder when the file is missing; reusing that folder for the DOCX
   would delete the PDF base job of the same project. baseJob gets a third parameter
   `name: string = PDF`; the folder is `pw-base-${who.name}` for PDF (unchanged) and
   `pw-base-${who.name}-${extension}` (e.g. pw-base-alice-docx) for any other name. Every existing
   call with two arguments keeps its behaviour.
7. **Proof in the Playwright state itself.** For a shot with a file other than PDF the loop asserts
   the heading `#pii-review h2` equals that file name (proves the DOCX job), and for the
   render_timeout state in French projects asserts the card text contains U+2011 and does not
   contain "z-le" (proves the deployed catalogue, not only the repo file).

## Interfaces (current state, executor greps before use)

- php/src/ReviewPlaceholder.vue line 326 to 327: `case 'render_timeout': return [t('pii_redaction',
  'The document is too complex to convert'), t('pii_redaction', 'Upload it as PDF and analyse that.')]`.
- php/l10n: de/de_DE/en .js line 62 and .json line 61, fr.js line 62, fr.json line 61 hold
  "Upload it as PDF and analyse that." (fr value "Téléversez-le en PDF et analysez celui-ci.").
  The .js files are `OC.L10N.register(...)` around one JSON object (see `_js_catalogue` in
  test_trilingual.py); keep key order and formatting, replace the key in place.
- backend/tests/test_trilingual.py lines 341 to 377: RENDER_TIMEOUT_TITLE, RENDER_TIMEOUT_REMEDY,
  RENDER_TIMEOUT_TEXTS, `_js_catalogue(language)`, `test_the_render_timeout_card_is_in_every_language`;
  constants NBSP (line 145), PHP_L10N, PHP_ROOT, `load_php_catalogues()`, `forms(value)`.
- backend/tests/test_playwright_contract.py: SUITE (line 28), `read(name)`, `specs()`, check
  functions returning `list[str]` with a `test_...` and a `test_self_...` each (pattern of
  `closed_list_problems` lines 199 and 295).
- ci/playwright/review.spec.ts: `type ForgedShot = { state; forged; check? }` (line 135),
  `FAILURE_REASONS` (line 139 to 147), `FORGED` with `...FAILURE_REASONS.map(...)` (line 171),
  the loop in test 'Prüfseite: Warteschlange, Lauf, Fehlgründe und Abgelaufen (geschlossene Liste)'
  (line 189: `const jobId = await baseJob(who, testInfo);`). Imports DOCX, PDF, language already.
- ci/playwright/helpers.ts: `PDF = 'Bescheid 2026-114.pdf'`, `DOCX = 'Antrag.docx'` (lines 28,
  29), `language(testInfo)` (line 123), `baseJob(who, testInfo)` (line 530), `davFind`,
  `davFreshFolder`, `upload`, `davStat`, `jobInReview`.
- Screenshots: `screenshots/${project}__pruefseite__${state}.png`, artifact
  `playwright-<server-version>-<runner>-<database>` of .github/workflows/deploy-harp.yml line 715;
  projects in ci/playwright/playwright.config.ts lines 24 to 35.

<tasks>

<task type="auto" tdd="true">
  <name>Task A (RED): pin the new texts, U+2011 and the DOCX state</name>
  <files>backend/tests/test_trilingual.py, backend/tests/test_playwright_contract.py</files>
  <behavior>
    - test_the_render_timeout_card_is_in_every_language (changed): RENDER_TIMEOUT_REMEDY is the new msgid, RENDER_TIMEOUT_TEXTS hold the decision 1 values; the old msgid is a key of no catalogue (.json and .js) and is absent from ReviewPlaceholder.vue
    - test_the_render_timeout_remedy_keeps_its_pronoun_hyphens_together (new): the fr remedy contains NB_HYPHEN exactly twice and breakable_hyphen_findings(fr remedy) == []
    - test_self_breakable_hyphen_check_fires_on_a_plain_hyphen (new): findings for "Enregistrez-le en PDF" and "celui-ci" are non-empty, for the NB_HYPHEN forms empty, for "PDF/UA-1" and "2026-114" empty
    - test_the_render_timeout_state_runs_on_a_docx (new): failure_file_problems(read("review.spec.ts"), read("helpers.ts")) == []
    - test_self_failure_file_check_finds_a_pdf_and_a_second_reason (new): the check reports a FAILURE_FILES with render_timeout: PDF, one with an extra render_failed: DOCX, a spec without FAILURE_FILES, and helpers whose DOCX is not 'Antrag.docx'
  </behavior>
  <action>
  test_trilingual.py, section "quick 261128-st4: the card of render_timeout": add NB_HYPHEN =
  chr(0x2011) next to NBSP (line 145). Set RENDER_TIMEOUT_REMEDY = "Save it as PDF, upload it and
  check again." and RENDER_TIMEOUT_TEXTS remedy values per decision 1 (build the French one with
  NB_HYPHEN so the source of the test stays ASCII-readable: "Enregistrez" + NB_HYPHEN + "le en PDF,
  téléversez" + NB_HYPHEN + "le et relancez l'analyse."); German strings literal with real ü.
  Add OLD_RENDER_TIMEOUT_REMEDY = "Upload it as PDF and analyse that." and in the card test assert
  it is in no catalogue (both sources, all four languages) and not in the Vue file. Add a pure
  function breakable_hyphen_findings(text) -> list[str] that reports every ASCII "-" directly
  between a letter and a French clitic (le, la, les, lui, leur, moi, toi, nous, vous, en, y, ci,
  là) followed by a word boundary; then the new test and its self test of the behavior block.
  Comment the owner decision (29.11.2026, line broke at "celui-ci" at 375 px).

  test_playwright_contract.py: add failure_file_problems(spec, helpers) -> list[str]: finds the
  object literal of `const FAILURE_FILES` in the spec (regex up to the closing brace), parses its
  `reason: CONSTANT` pairs; problems when the literal is missing, when the pairs are not exactly
  {"render_timeout": "DOCX"}, when the spec does not pass the file to baseJob (regex
  `baseJob\(who, testInfo, ` present), and when helpers lacks `export const DOCX = 'Antrag.docx'`
  or a baseJob signature with `name: string = PDF`. Add the test and the self test (inline
  strings, like test_self_closed_list_check_finds_an_extra_value). Comment: render_timeout only
  arises in soffice (DOCX/ODT), owner 29.11.2026.

  Run both files: exactly 3 failures (the card test, the hyphen test, the contract test), the two
  self tests pass. Commit only these two files as street1983nk <k.cherif@outlook.de>:
  "test(quick-261129-daj): render_timeout card text, French non-breaking hyphen, docx state".
  No closes/fixes #N, no Claude-Session line, no Co-Authored-By. Never `python -` or `python -c`.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && { uv run pytest tests/test_trilingual.py tests/test_playwright_contract.py -q 2>&1 || true; } | tail -6 | tee /dev/stderr | grep -qE "^3 failed" && uv run pytest -q tests/test_trilingual.py tests/test_playwright_contract.py -k "self_breakable or self_failure_file" 2>&1 | tail -2 && uv run ruff check tests/test_trilingual.py tests/test_playwright_contract.py && uv run ruff format --check tests/test_trilingual.py tests/test_playwright_contract.py && git log -1 --format="%an <%ae> %s"</automated>
  </verify>
  <done>3 failed exactly (card, hyphen, contract), self tests green, ruff clean, RED commit by street1983nk with only the two test files.</done>
</task>

<task type="auto">
  <name>Task B (GREEN): Vue msgid, catalogues, 02-TEXTS row, DOCX state in Playwright</name>
  <files>php/src/ReviewPlaceholder.vue, php/l10n/de.json, php/l10n/de.js, php/l10n/de_DE.json, php/l10n/de_DE.js, php/l10n/en.json, php/l10n/en.js, php/l10n/fr.json, php/l10n/fr.js, ci/playwright/helpers.ts, ci/playwright/review.spec.ts, .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md</files>
  <action>
  Texts (per decision 1 and 2): in ReviewPlaceholder.vue case 'render_timeout' replace only the
  second msgid with "Save it as PDF, upload it and check again.". In all eight catalogue files
  replace the key "Upload it as PDF and analyse that." in place (same line, same order) by the new
  key with the value of decision 1; write U+2011 as the literal character in fr.json and fr.js
  (use the Edit tool with the literal character, then confirm with grep -c $'‑' = 1 line per
  file). de and de_DE byte identical. 02-TEXTS.md row "`render_timeout` A (Quick 261128-st4)":
  rename to "`render_timeout` A (Quick 261128-st4, Quick 261129-daj)", put the new EN, DE, DE,
  FR values (FR with U+2011 literal), and add a bullet under "Hinweise" after the render_timeout
  bullet: "`render_timeout` zweite Zeile (Owner-Abnahme 29.11.2026, Quick 261129-daj): neuer
  Wortlaut; im Französischen geschützte Bindestriche U+2011 in Enregistrez‑le und téléversez‑le,
  damit die Zeile bei 375 px nicht am Bindestrich bricht; Apostroph wie im übrigen Katalog ASCII."
  Real umlauts, no em or en dash.

  Playwright (per decisions 4, 6, 7): helpers.ts baseJob(who, testInfo, name: string = PDF):
  folder `pw-base-${who.name}` when name === PDF, else `pw-base-${who.name}-` plus the lower-case
  extension of name; davFind, davFreshFolder, upload and davStat use name instead of PDF; update
  its doc comment (one base job per project user and fixture). review.spec.ts: add
  `const FAILURE_FILES: Partial<Record<(typeof FAILURE_REASONS)[number], string>> = { render_timeout: DOCX };`
  after FAILURE_REASONS with a comment (render_timeout only arises in soffice for DOCX/ODT, owner
  29.11.2026); ForgedShot gets `file?: string`; the FAILURE_REASONS map sets
  `file: FAILURE_FILES[reason]`. In the forged test keep a Map from file name to job id, filled
  lazily with `await baseJob(who, testInfo, shot.file ?? PDF)` before forgeState (login stays
  where it is; the PDF job is still created first). After shot.check: when shot.file is set,
  `await expect(page.locator('#pii-review h2')).toHaveText(shot.file)`; when shot.state is
  'fehlgeschlagen-render_timeout' and language(testInfo) === 'fr', the visible
  `#pii-review .pii-note__text` contains '‑' and not 'z-le'. No fixed waits, no .only, the
  one screenshot helper (contract hygiene). Update the header comment of review.spec.ts (forged
  states on a real job, render_timeout on the DOCX).

  Then run test_trilingual.py, test_playwright_contract.py and test_public_texts.py (all green),
  in php/: npm run typecheck and npm run build; in ci/playwright: npx tsc --noEmit -p
  tsconfig.json. Commit these twelve files as street1983nk <k.cherif@outlook.de>:
  "fix(quick-261129-daj): render_timeout card text, docx state and French non-breaking hyphen",
  same rules as Task A.
  </action>
  <verify>
    <automated>set -o pipefail && cd /c/Users/Student/nextcloud-pii-redaction && (cd backend && uv run pytest -q tests/test_trilingual.py tests/test_playwright_contract.py tests/test_public_texts.py 2>&1 | tail -2) && test "$(grep -rl 'Upload it as PDF and analyse that' php/src php/l10n backend/tests ci || true)" = "" && for f in php/l10n/*.json php/l10n/*.js; do grep -c 'Save it as PDF, upload it and check again.' "$f"; done && grep -c $'‑' php/l10n/fr.json php/l10n/fr.js && cmp php/l10n/de.json php/l10n/de_DE.json && grep -c 'Owner-Abnahme 29.11.2026' .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md && (cd php && npm run typecheck 2>&1 | tail -3 && npm run build 2>&1 | tail -3) && (cd ci/playwright && npx tsc --noEmit -p tsconfig.json) && git log -2 --format="%an <%ae> %s"</automated>
  </verify>
  <done>The three test files green; old msgid nowhere; new msgid once in each of eight catalogue files; U+2011 in both French files; de and de_DE identical; 02-TEXTS note present; php typecheck and build and Playwright tsc clean; GREEN commit by street1983nk.</done>
</task>

<task type="auto">
  <name>Task C: Full gates, STATE row, SUMMARY and docs commit</name>
  <files>.planning/STATE.md, .planning/quick/261129-daj-render-timeout-karte-text-docx-testfall-/SUMMARY.md, .planning/quick/261129-daj-render-timeout-karte-text-docx-testfall-/PLAN.md</files>
  <action>
  From backend/: ruff check and ruff format --check on . ../scripts ../ci,
  PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright, uv run vulture, full pytest. Expected:
  1917 passed (1913 + 4 new tests), 77 skipped. Fix until green (files of this quick only).

  .planning/STATE.md: append to the end of the "Quick Tasks Completed" table exactly
  | 261129-daj | 2026-11-29 | render_timeout card: owner text, docx fixture, French non-breaking hyphen | done, push pending |
  SUMMARY.md (frontmatter like 261129-aq1: quick_id, key-files, commits, status "done, push
  pending"): the three owner items and what changed; the final EN/DE/FR wording with the two
  deviations of decision 1 (U+2011, ASCII apostrophe) for owner veto; the browser rationale of
  decision 2; the reason/format check of decision 5 as a list (only render_timeout moved); the
  fresh grep of the other French breakable pronoun hyphens (decision 3) as an open owner question;
  gate results with pytest counts; commit hashes; push pending. How to read the visual proof: the
  next deploy-harp run after the owner's push, artifact playwright-<server-version>-<runner>-<database>
  (NC 35 leg as in run 46230000869), folder screenshots/, files
  <project>__pruefseite__fehlgeschlagen-render_timeout.png for the projects en-w375/w768/w1280
  light and dark, en-w1280-contrast, de-w375-light, de-w1280-dark, de-du-w375-light, fr-w375-light,
  fr-w1280-dark (768 exists in English only, as in the project list); expected: heading
  "Antrag.docx", second line in the new wording, in fr-w375-light "Enregistrez‑le" and
  "téléversez‑le" each on one line; the other fehlgeschlagen-* pictures still show
  "Bescheid 2026-114.pdf". Commit PLAN.md, SUMMARY.md and STATE.md as
  "docs(quick-261129-daj): plan, summary and state row", same rules. Never push, never touch
  .planning/debug/, never `python -` or `python -c`, no em or en dashes.
  </action>
  <verify>
    <automated>cd /c/Users/Student/nextcloud-pii-redaction/backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && grep -c "^| 261129-daj " ../.planning/STATE.md && git log -3 --format="%an <%ae> %s" && git log -3 --format=%B | grep -ciE "closes|fixes #|Claude-Session|Co-Authored-By" | grep -qx 0 && git status --short</automated>
  </verify>
  <done>Three commits (test, fix, docs) by street1983nk; all gates green, 1917 passed and 77 skipped; STATE row once; nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| catalogue to browser | translated strings rendered by Vue text interpolation (escaped) |
| Playwright to the CI Nextcloud | test users upload the fixed fixture Antrag.docx over WebDAV |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261129-daj-01 | Tampering / XSS | ReviewPlaceholder.vue card text | mitigate | the line stays plain t() text in mustache interpolation; no v-html, no markup in the catalogue (decision 2 rejects the nowrap span for that reason) |
| T-261129-daj-02 | Information Disclosure | screenshots of the DOCX state | accept | Antrag.docx is a synthetic fixture of ci/make_fixtures.py with invented names; the file name is already shown in bereit-docx |
| T-261129-daj-03 | Tampering | the PDF base job of the forged states | mitigate | the DOCX gets its own folder pw-base-<user>-docx (decision 6), so davFreshFolder never deletes the PDF base |
| T-261129-daj-04 | Repudiation | owner wording | mitigate | German byte exact pinned in test_trilingual.py; deviations in EN/FR named in SUMMARY.md for owner veto; 02-TEXTS.md note "Owner-Abnahme 29.11.2026" |
</threat_model>

<verification>
git log -3 --format="%an <%ae> %s" shows one test, one fix and one docs commit by street1983nk
<k.cherif@outlook.de>, none with closes/fixes #N, Claude-Session or Co-Authored-By; the old msgid
is gone from php/, backend/tests and ci/; git status shows only .planning/debug/ untracked;
nothing pushed.
</verification>

<success_criteria>
Locally: all gates green with 1917 passed, 77 skipped; php typecheck/build and Playwright tsc clean.
Next deploy-harp run after the owner pushes: the forged-state test is green in all twelve projects,
fehlgeschlagen-render_timeout shows Antrag.docx with the new second line, the French 375 px picture
keeps "Enregistrez‑le" and "téléversez‑le" unbroken, every other fehlgeschlagen-* picture is
unchanged on Bescheid 2026-114.pdf.
</success_criteria>

<output>
Create `.planning/quick/261129-daj-render-timeout-karte-text-docx-testfall-/SUMMARY.md` when done
</output>
