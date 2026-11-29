---
quick_id: 261129-do6
phase: quick-261129-do6
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - backend/tests/test_trilingual.py
  - php/l10n/fr.json
  - php/l10n/fr.js
  - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
  - .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-UI-SPEC.md
  - .planning/STATE.md
  - .planning/quick/261129-do6-franzoesische-pronomen-bindestriche-gesc/PLAN.md
  - .planning/quick/261129-do6-franzoesische-pronomen-bindestriche-gesc/SUMMARY.md
autonomous: true
requirements: [QUICK-261129-do6]
date: 2026-11-29
must_haves:
  truths:
    - "No value of php/l10n/fr.json, php/l10n/fr.js, backend/l10n/fr.json or backend/l10n/fr.js has an ASCII hyphen-minus between a letter and a French clitic or demonstrative (le, la, les, lui, leur, moi, toi, nous, vous, en, y, ci, là, il, elle, ils, elles, on, je, tu, t) unless that exact word is on FRENCH_PLAIN_HYPHENS"
    - "These 14 hyphens are U+2011 in php/l10n/fr.json and php/l10n/fr.js: Rechargez‑la (key 'Load it again. If it persists, tell your administrators.'), Enregistrez‑le and celui‑ci ('It may be damaged. Save it as PDF and analyse that.'), Relancez‑la ('The analysis was stopped. Start it again later.'), alignez‑les ('Minor version difference. ...'), Enregistrez‑le ('Save it without a password and analyse the file again.'), celui‑ci ('Save the file again as PDF, DOCX or ODT and analyse that.'), Ouvrez‑le, enregistrez‑le, celui‑ci ('Open it in the original program, save it again and analyse that.'), Divisez‑le ('It exceeds a safety limit. ...'), Divisez‑le ('Split it into parts of at most 300 pages ...'), Enregistrez‑le and celui‑ci ('It was not analysed, for protection. ...'); with the two of render_timeout each file holds U+2011 exactly 16 times"
    - "The only plain ASCII hyphen left in a French value is 'peut-être' (compound adverb, a break after its hyphen reads normally); it is the single entry of FRENCH_PLAIN_HYPHENS, and the set of plain-hyphen words in the French values equals that allow list exactly (no stale entry)"
    - "Apostrophes stay ASCII U+0027 (owner confirmed); no U+2019 enters fr.json or fr.js"
    - "fr.json and fr.js parse, carry the same translations object, are UTF-8 without BOM and LF only; de, de_DE and en catalogues (.json and .js) and every English key are byte-unchanged"
    - "A self test proves the pronoun check fires on plain Rechargez-la, Relancez-la, alignez-les, Ouvrez-le, Divisez-le, celui-ci, celle-là, allez-y, prenez-en, dites-moi and a-t-il, stays silent on the U+2011 forms, on peut-être, PDF/UA-1, 2026-114, and on an allowed word"
    - "RED first: the three new catalogue tests fail on the current fr catalogue; GREEN after the substitution"
    - "All gates green: ruff check/format on . ../scripts ../ci, pyright latest 0 errors, vulture, full pytest 1921 passed (1917 + 4 new) and 77 skipped; php npm run typecheck and npm run build; ci/playwright npx tsc --noEmit -p tsconfig.json"
  artifacts:
    - path: "backend/tests/test_trilingual.py"
      provides: "catalogue-wide pronoun hyphen gate, allow list, plain-hyphen audit, U+2011 count, self test"
      contains: "FRENCH_PLAIN_HYPHENS"
    - path: "php/l10n/fr.json"
      provides: "French catalogue with protected pronoun hyphens"
      contains: "Rechargez‑la"
    - path: "php/l10n/fr.js"
      provides: "same translations as fr.json"
      contains: "Rechargez‑la"
  key_links:
    - from: "backend/tests/test_trilingual.py"
      to: "php/l10n/fr.json, php/l10n/fr.js, backend/l10n/fr.json, backend/l10n/fr.js"
      via: "load_php_catalogues(), _js_catalogue('fr') and the backend catalogue loader of the same file"
      pattern: "breakable_hyphen_findings"
    - from: "php/l10n/fr.js"
      to: "php/l10n/fr.json"
      via: "same translations object (asserted equal)"
      pattern: "_js_catalogue\\(\"fr\"\\) == "
---

# Plan

Owner decision 29.11.2026, answer to the open question of quick 261129-daj (SUMMARY.md section
"Open owner question"): protect every breakable French pronoun or demonstrative hyphen of the
user-facing French catalogue with U+2011, not only the render_timeout line. Keep the ASCII
apostrophe. Leave ordinary compound-word hyphens unless a break there reads wrong; list what was
changed and what was left. Generalise breakable_hyphen_findings into a catalogue-wide gate with a
self test and an explicit allow list, RED then GREEN. No change to German or English.

## Planner decisions

1. **Inventory (fresh grep at planning time, fr.json line numbers; fr.js is the same +1).** Plain
   hyphens in French values: 35 Rechargez-la; 59 peut-être, Enregistrez-le, celui-ci; 63
   Relancez-la; 84 alignez-les; 110 Enregistrez-le; 112 celui-ci; 114 Ouvrez-le, enregistrez-le,
   celui-ci; 116 Divisez-le; 118 Divisez-le; 120 Enregistrez-le, celui-ci. That is 14 pronoun or
   demonstrative hyphens (changed) plus peut-être (left). Line 61 (render_timeout) already has two
   U+2011. The hyphens on lines 105, 107, 109, 123 (end-to-end, password-protected) are in the
   English keys and are never touched (a changed key would break t()). backend/l10n/fr.json and
   fr.js hold no hyphen; they are scanned by the gate anyway (same "user-facing French catalogue"
   rule, zero cost).
2. **peut-être stays a plain hyphen.** It is a lexical compound adverb, not imperative + pronoun;
   French typography allows a break after its hyphen ("peut-" / "être" reads as one word split at
   its joint), unlike "Enregistrez-" / "le", which strands a pronoun at the start of a line.
   It is the single entry of the allow list, with this reason as a comment.
3. **Allow list design.** FRENCH_PLAIN_HYPHENS: dict[str, str] mapping each intended plain-hyphen
   word to its reason ({"peut-être": "compound adverb, a break after the hyphen reads normally"}).
   breakable_hyphen_findings(text, allowed=FRENCH_PLAIN_HYPHENS) drops findings that are keys of
   allowed (an intended pronoun hyphen could be allowed the same way). A second pure function
   plain_hyphen_words(text) -> list[str] returns every word joined by an ASCII "-" (regex of
   letters, then one or more groups of "-" plus letters, Unicode letters only, so "2026-114" and
   "PDF/UA-1" with digits do not count). The audit test requires the set of plain-hyphen words
   over all French values to equal set(FRENCH_PLAIN_HYPHENS): every plain hyphen is a conscious
   decision, and a stale allow list entry fails too.
4. **Clitic set widened** from (le, la, les, lui, leur, moi, toi, nous, vous, en, y, ci, là) by the
   inversion clitics il, elle, ils, elles, on, je, tu and the euphonic t ("a-t-il"), so later
   texts like "Voulez-vous" or "a-t-il" are caught. Keep FRENCH_CLITICS a tuple and the compiled
   _BREAKABLE_HYPHEN; longest alternatives first (les before le, elles before elle, ils before
   il) so findall reports the whole word; keep the trailing \b.
5. **Substitution method.** The forms occur only in French values (keys are English), so a fixed
   sed list on fr.json and fr.js is exact: NBH=$'‑' in Git Bash, then
   sed -i -e "s/Rechargez-la/Rechargez${NBH}la/g" for each of Rechargez-la, Enregistrez-le,
   enregistrez-le, celui-ci, Relancez-la, alignez-les, Ouvrez-le, Divisez-le (8 expressions, one
   sed call per file). Both files have 0 CR today; sed -i in Git Bash keeps LF. No `python -`,
   no `python -c`, no JSON re-serialisation (keeps key order, indentation and the literal NBSP).
   The Edit tool with the literal character is an acceptable alternative.
6. **Text registers.** 02-TEXTS.md (rows encrypted_document A, wrong_type A, damaged A,
   too_large A, too_many_pages A, unsafe_content A) and 01-UI-SPEC.md (rows "Seite nicht
   abrufbar, Satz", render_failed, out_of_memory, version_patch_differs) carry the same French
   cells; the same sed list keeps them equal to the catalogue (grep at planning time: these forms
   occur nowhere else in the two files). No test reads their French text. Historical SUMMARYs and
   PLANs of earlier phases and quicks stay as written (record of the past). 02-TEXTS.md gets one
   bullet under "Hinweise".
7. **Playwright and other tests.** Grep at planning time: no file under ci/ (Playwright specs,
   helpers) and no backend test other than test_trilingual.py contains any of the eight plain
   forms; review.spec.ts already asserts for the fr render_timeout card "contains U+2011, not
   z-le", which stays true. docs/ and README.fr.md contain none of these UI strings. The executor
   re-runs the grep (verify of Task B) and updates any hit to U+2011.

## Interfaces (current state, executor greps before use)

backend/tests/test_trilingual.py:
- constants line 142 to 150: PHP_ROOT, PHP_L10N, PHP_LANGUAGES, NBSP, NB_HYPHEN = chr(0x2011);
  backend side L10N = BACKEND_ROOT / "l10n" (line 28) and its loader in the first part of the file
  (grep "def load" to find the backend catalogue loader; backend .js read like _js_catalogue).
- load_php_catalogues() (line 176), forms(value) (line 184), type Value = str | list[str].
- section "quick 261128-st4: the card of render_timeout" (line 342 on): RENDER_TIMEOUT_FR_REMEDY,
  FRENCH_CLITICS (line 362), _BREAKABLE_HYPHEN, breakable_hyphen_findings(text) (line 366),
  _js_catalogue(language) (line 371), test_the_render_timeout_remedy_keeps_its_pronoun_hyphens_together,
  test_self_breakable_hyphen_check_fires_on_a_plain_hyphen (line 407, its six assertions must keep
  passing unchanged).

<tasks>

<task type="auto" tdd="true">
  <name>Task A (RED): catalogue-wide pronoun hyphen gate with allow list and self test</name>
  <files>backend/tests/test_trilingual.py</files>
  <behavior>
    - test_the_french_catalogues_keep_every_pronoun_hyphen_together (new): for php fr.json, php fr.js, backend fr.json, backend fr.js, every form of every value gives breakable_hyphen_findings(...) == []; the failure message names source, key and findings. RED: fails (14 findings in each php file)
    - test_every_plain_french_hyphen_is_on_the_allow_list (new): the set of plain_hyphen_words over all php fr.json values equals set(FRENCH_PLAIN_HYPHENS) == {"peut-être"}, and fr.js gives the same set. RED: fails (extra words)
    - test_the_french_catalogue_protects_sixteen_hyphens_in_sync (new): _js_catalogue("fr") == load_php_catalogues()["fr"]; the U+2011 count over all php fr values is 16 in .json and in .js; both raw files contain no "\r", no U+2019, and do not start with a BOM. RED: fails (count 2)
    - test_self_pronoun_hyphen_check_covers_every_clitic_and_the_allow_list (new, green in RED): findings non-empty for "Rechargez-la.", "Relancez-la plus tard", "alignez-les à", "Ouvrez-le dans", "Divisez-le en", "celui-ci", "celle-là", "allez-y", "prenez-en", "dites-moi", "Voulez-vous", "a-t-il"; longest alternatives win, so "alignez-les à" reports ["alignez-les"], not "alignez-le"; empty for the NB_HYPHEN forms, "Il est peut-être endommagé", "PDF/UA-1 et 2026-114", and for breakable_hyphen_findings("Rechargez-la", allowed={"Rechargez-la": "test"}); plain_hyphen_words("Il est peut-être endommagé, Enregistrez-le") == ["peut-être", "Enregistrez-le"], plain_hyphen_words with NB_HYPHEN or digits only == []
  </behavior>
  <action>
  In the render_timeout section of test_trilingual.py (keep every existing test and assertion;
  test_self_breakable_hyphen_check_fires_on_a_plain_hyphen stays as is): widen FRENCH_CLITICS per
  decision 4 and order alternatives longest first; add FRENCH_PLAIN_HYPHENS per decision 3 with the
  peut-être reason as comment; give breakable_hyphen_findings a keyword parameter
  allowed: Mapping[str, str] = FRENCH_PLAIN_HYPHENS (import Mapping from collections.abc) that
  drops allowed words; add plain_hyphen_words(text) per decision 3; add a small helper
  _french_sources() -> list[tuple[str, dict[str, Value]]] returning php fr.json, php fr.js,
  backend fr.json and backend fr.js (reuse the existing loaders; read the backend .js the same way
  as _js_catalogue, parametrised by directory if needed, without changing _js_catalogue's call
  sites). Then the four tests of the behavior block. Comment block above: owner decision
  29.11.2026 (quick 261129-do6), every breakable pronoun or demonstrative hyphen of the French
  catalogue is U+2011, apostrophe stays ASCII, compound hyphens only on the allow list with a
  reason. Section heading comment "quick 261129-do6: French pronoun hyphens".

  Run test_trilingual.py: exactly 3 failures (the three catalogue tests), the new self test and
  every existing test pass. ruff check and ruff format on the file. Commit only this file as
  street1983nk <k.cherif@outlook.de> (git -c user.name=street1983nk -c user.email=k.cherif@outlook.de
  commit): "test(quick-261129-do6): French pronoun hyphens must be non-breaking in the whole
  catalogue". No closes/fixes #N, no Claude-Session line, no Co-Authored-By. Never `python -` or
  `python -c`. Never touch .planning/debug/.
  </action>
  <verify>
    <automated>cd /c/Users/Student/nextcloud-pii-redaction/backend && set -o pipefail && { uv run pytest tests/test_trilingual.py -q 2>&1 || true; } | tail -6 | tee /dev/stderr | grep -qE "^3 failed" && uv run pytest -q tests/test_trilingual.py -k "self_pronoun_hyphen or self_breakable_hyphen" 2>&1 | tail -2 | grep -qE "2 passed" && uv run ruff check tests/test_trilingual.py && uv run ruff format --check tests/test_trilingual.py && git log -1 --format="%an <%ae> %s" | grep -q "^street1983nk <k.cherif@outlook.de> test(quick-261129-do6)" && test "$(git show --name-only --format= HEAD)" = "backend/tests/test_trilingual.py"</automated>
  </verify>
  <done>3 failed exactly (the three catalogue tests), both self tests green, ruff clean, RED commit by street1983nk with only test_trilingual.py.</done>
</task>

<task type="auto">
  <name>Task B (GREEN): U+2011 in fr.json and fr.js, text registers, Playwright and test grep</name>
  <files>php/l10n/fr.json, php/l10n/fr.js, .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md, .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-UI-SPEC.md</files>
  <action>
  Apply decision 5: one sed call per file with the eight expressions on php/l10n/fr.json and
  php/l10n/fr.js (keys are English, so only values change). Confirm: U+2011 count 16 per file
  (grep -o $'‑' FILE | wc -l), no CR, both parse (the tests do that), git diff shows exactly
  10 changed lines per file (lines 35, 59, 63, 84, 110, 112, 114, 116, 118, 120 of fr.json, +1 in
  fr.js), peut-être unchanged. Do not touch de, de_DE, en or any key.

  Apply the same sed list to 02-TEXTS.md and 01-UI-SPEC.md (decision 6); git diff shows 6 changed
  lines in 02-TEXTS.md and 4 in 01-UI-SPEC.md, only French cells. Add under "Hinweise" of
  02-TEXTS.md, after the render_timeout second-line bullet: "- Französische Pronomen-Bindestriche
  (Owner 29.11.2026, Quick 261129-do6): Jeder Bindestrich zwischen Verb und Pronomen oder vor -ci
  und -là ist U+2011, damit keine Zeile mit einem abgetrennten Pronomen beginnt (Rechargez‑la,
  Enregistrez‑le, celui‑ci, Relancez‑la, alignez‑les, Ouvrez‑le, Divisez‑le); "peut-être" behält
  den normalen Bindestrich (Wortfuge, Umbruch liest sich normal); Apostroph bleibt ASCII." Real
  umlauts, no em or en dash.

  Re-run the grep of decision 7 on ci/, backend/tests (except test_trilingual.py), docs/, README*,
  php/src: none of the eight plain forms may remain; update any hit to U+2011 (planning grep: none).
  Run test_trilingual.py, test_public_texts.py and test_playwright_contract.py (all green). In
  php/: npm run typecheck and npm run build. In ci/playwright: npx tsc --noEmit -p tsconfig.json.
  Commit php/l10n/fr.json and php/l10n/fr.js only as street1983nk <k.cherif@outlook.de>:
  "fix(quick-261129-do6): non-breaking hyphen for every French pronoun in the catalogue", same
  rules as Task A. The two planning docs go into the docs commit of Task C.
  </action>
  <verify>
    <automated>set -o pipefail && cd /c/Users/Student/nextcloud-pii-redaction && NBH=$'‑' && for f in php/l10n/fr.json php/l10n/fr.js; do test "$(grep -o "$NBH" $f | wc -l)" -eq 16 && test "$(grep -c $'\r' $f || true)" -eq 0; done && test "$(grep -rlE '(Rechargez|Relancez|alignez|Ouvrez|Divisez|Enregistrez|enregistrez|celui)-' php/l10n php/src ci docs README* backend/l10n --exclude-dir=node_modules || true)" = "" && test "$(git diff --name-only HEAD~1 HEAD -- php/l10n)" = "$(printf 'php/l10n/fr.js\nphp/l10n/fr.json')" && (cd backend && uv run pytest -q tests/test_trilingual.py tests/test_public_texts.py tests/test_playwright_contract.py 2>&1 | tail -2 | grep -qE "passed" && ! uv run pytest -q tests/test_trilingual.py 2>&1 | tail -2 | grep -q failed) && (cd php && npm run typecheck && npm run build) && (cd ci/playwright && npx tsc --noEmit -p tsconfig.json) && git log -1 --format="%an <%ae> %s" | grep -q "^street1983nk <k.cherif@outlook.de> fix(quick-261129-do6)"</automated>
  </verify>
  <done>fr.json and fr.js each hold 16 U+2011, only peut-être keeps a plain hyphen, same translations, LF, UTF-8; de/de_DE/en untouched; no plain form left in php, ci, docs, READMEs; the two text registers updated (uncommitted until Task C); trilingual, public texts and contract tests green; php typecheck and build and Playwright tsc clean; GREEN commit by street1983nk with only the two French files.</done>
</task>

<task type="auto">
  <name>Task C: full gates, STATE row, SUMMARY and docs commit</name>
  <files>.planning/STATE.md, .planning/quick/261129-do6-franzoesische-pronomen-bindestriche-gesc/SUMMARY.md, .planning/quick/261129-do6-franzoesische-pronomen-bindestriche-gesc/PLAN.md, .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md, .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-UI-SPEC.md</files>
  <action>
  From backend/: uv run ruff check . ../scripts ../ci, uv run ruff format --check . ../scripts
  ../ci, PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright, uv run vulture, full uv run pytest -q.
  Expected 1921 passed (1917 + 4 new), 77 skipped. Fix until green (files of this quick only).

  .planning/STATE.md: append to the end of the "Quick Tasks Completed" table exactly
  | 261129-do6 | 2026-11-29 | French pronoun hyphens protected with U+2011 in the whole catalogue | done, push pending |

  SUMMARY.md (frontmatter like 261129-daj: quick_id, phase, plan, type, date, key-files, commits
  test/fix/docs, status "done, push pending"): owner decision; table "changed" with key, old and
  new French value for the ten lines (14 hyphens); "deliberately left" list: peut-être (reason of
  decision 2), the English keys end-to-end / password-protected / End-to-end (keys, never
  translated text), apostrophes ASCII (owner); the gate design (clitic set, allow list, plain-hyphen
  audit, count 16, sync); grep result of decision 7 (Playwright, tests, docs); gate results with
  pytest counts; commit hashes; visual proof after the owner's push: next deploy-harp run, NC 35
  artifact, screenshots/fr-w375-light__* and fr-w1280-dark__* of the affected cards (render_failed,
  out_of_memory, encrypted_document, wrong_type, damaged, too_large, too_many_pages,
  unsafe_content, the page-load error and the admin banner version_patch_differs), no line
  starting with a stranded pronoun. Commit PLAN.md, SUMMARY.md, STATE.md, 02-TEXTS.md and
  01-UI-SPEC.md as street1983nk <k.cherif@outlook.de>: "docs(quick-261129-do6): plan, summary,
  state row and French text registers", same rules. Never push, never touch .planning/debug/,
  never `python -` or `python -c`, no em or en dashes in any written text.
  </action>
  <verify>
    <automated>cd /c/Users/Student/nextcloud-pii-redaction/backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 | tee /dev/stderr | grep -qE "1921 passed.*77 skipped" && test "$(grep -c '^| 261129-do6 ' ../.planning/STATE.md)" -eq 1 && git log -3 --format="%an <%ae> %s" | tee /dev/stderr | grep -c "^street1983nk <k.cherif@outlook.de> .*(quick-261129-do6)" | grep -qx 3 && ! git log -3 --format=%B | grep -qiE "claude-session|co-authored-by|(closes|fixes|resolves) #" && test "$(git status --porcelain | grep -v '^?? .planning/debug/' || true)" = ""</automated>
  </verify>
  <done>Three commits (test, fix, docs) by street1983nk; all gates green, 1921 passed and 77 skipped; STATE row once; working tree clean except .planning/debug/; nothing pushed.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| catalogue to browser | translated strings rendered by Vue text interpolation (escaped) |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261129-do6-01 | Tampering | php/l10n/fr.json and fr.js | mitigate | substitution only in values via a fixed list of eight literal forms; test asserts .js equals .json, parseable, LF, no BOM; keys and de/de_DE/en byte-unchanged (verify checks the commit touches only the two French files) |
| T-261129-do6-02 | Tampering / XSS | card and banner texts | mitigate | U+2011 is a plain character in mustache interpolation; no markup, no v-html, no invisible joiner (rejected in 261129-daj decision 2) |
| T-261129-do6-03 | Repudiation | owner wording | mitigate | SUMMARY.md lists every changed and every deliberately left hyphen for owner veto; 02-TEXTS.md note "Owner 29.11.2026" |
</threat_model>

<verification>
git log -3 shows one test, one fix and one docs commit by street1983nk <k.cherif@outlook.de>, none
with closes/fixes #N, Claude-Session or Co-Authored-By; fr.json and fr.js hold 16 U+2011 each and
only peut-être as plain hyphen; de, de_DE and en unchanged; git status shows only .planning/debug/
untracked; nothing pushed.
</verification>

<success_criteria>
Locally: all gates green with 1921 passed, 77 skipped; php typecheck/build and Playwright tsc clean.
After the owner pushes: in the French 375 px screenshots no line of any card or banner starts with a
pronoun split off at a hyphen.
</success_criteria>

<output>
Create `.planning/quick/261129-do6-franzoesische-pronomen-bindestriche-gesc/SUMMARY.md` when done
</output>
