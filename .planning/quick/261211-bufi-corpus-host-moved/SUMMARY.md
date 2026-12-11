---
quick_id: 261211-bufi
date: 2026-12-11
commits: [5be15bf]
status: done, pushed 11.12.2026, CI proof green (run 48768717475)
---

# Quick 261211-bufi: the BuFI corpus source moved to its apex host

- Finding: run 48763978250 (a566646, first run after the 12 day pause) failed in its first
  step on both architectures: `BMBF_BuFI-2024_Hauptband.pdf was refused (redirect to host
  bundesbericht-forschung-innovation.de)`, exit 2, so the whole container suite never
  started. The message is the one quick 261128-jxe asked for, so the guard worked and named
  file and reason without a path.
- Cause, measured on 11.12.2026 with curl and the generic user agent:
  - `https://www.bundesbericht-forschung-innovation.de/files/BMBF_BuFI-2024_Hauptband.pdf`
    answers 301 to the apex host `bundesbericht-forschung-innovation.de`.
  - the apex answers 301 to `/wp-content/uploads/Bundesbericht-Forschung-und-Innovation-2024.pdf`
    on its own host, then 200 `application/pdf`, content length 42379911.
  - The site was rebuilt (WordPress paths). The apex host was in `ALLOWED_SUFFIXES` only as
    `.bundesbericht-forschung-innovation.de`, which needs a label in front, and not in
    `ALLOWED_HOSTS`, so the redirect was refused. No security hole, a moved source.
- The file itself is unchanged: downloaded on 11.12.2026, 42379911 bytes,
  sha256 531eb1088761403da79d0307fc851f9b001b55963c1d2b221d37770010c52620, byte for byte the
  pinned values of the table. The pin was not touched.
- Fix: the table and the allowlist now name the apex host
  `bundesbericht-forschung-innovation.de` instead of `www.…`. The redirect then stays on the
  same host, as it did before the rebuild. `www.…` is still accepted as a redirect target
  through `ALLOWED_SUFFIXES`. Nothing else in the chain changed: https only, port 443, no
  user part, size and hash still decide whether a file is kept.
- Owner-visible change: the source URL approved on 28.11.2026 now reads without `www.`. Same
  document, same site, proven identical bytes. The plan table in 02-24-PLAN.md carries the
  same URL, because `test_the_table_is_the_table_of_the_plan` compares code against the plan.
- Tests: `backend/tests/test_ci_fetch_corpus.py` has the apex host as allowed, with and
  without port 443, `www.…` as allowed, and two negative cases
  (`bundesbericht-forschung-innovation.de.evil.example`,
  `evilbundesbericht-forschung-innovation.de`). The control for a followed redirect now uses
  the apex host. 45 passed.
- Gates: ruff over ci and the test file clean, ruff format clean.
- End to end proof, local, 11.12.2026: `python -I ci/fetch_corpus.py <tmp>` fetched all ten
  documents, wrote manifest.json and printed FETCH-OK; the script writes a file only when
  size and hash match.
- CI proof DONE 11.12.2026: run 48768717475 (sha f34a52d) is green on amd64 and arm64. The
  corpus step fetched all ten documents, and the suite reached the measurements the failed run
  never got to, including the setsid line with escaped=0.
- Not part of this quick task: `pip-audit over the locked set` is red in the same push
  (48763978235): 30 advisories against filelock 4.2.7, fix version 4.3.0 (CVE-2026-144405
  needs 4.2.12). Same advisory wave that Findling closed on 09.12. by lifting its override
  floor to `filelock>=4.3.0`. Here the floor is `>=4.2.1` with `exclude-newer = 2026-11-03`,
  so the resolver stays at 4.2.7. Lifting it is a package change and needs the owner.
