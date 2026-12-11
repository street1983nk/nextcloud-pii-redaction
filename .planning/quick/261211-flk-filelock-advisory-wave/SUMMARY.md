---
quick_id: 261211-flk
date: 2026-12-11
commits: [f34a52d]
status: done, pushed 11.12.2026, CI proof green (runs 48768717598 and 48768717475)
---

# Quick 261211-flk: the second filelock advisory wave

- Finding: `pip-audit over the locked set` red in run 48763978235 (a566646): 30 advisories
  against filelock 4.2.7, `CVE-2026-144333` to `CVE-2026-144405`, fix version 4.3.0;
  `CVE-2026-144405` (UnixFileLock) alone is fixed in 4.2.12. Same wave that the Findling repo
  closed on 09.12.2026 by lifting its override floor to `filelock>=4.3.0`.
- Why the floor alone was not enough: `[tool.uv] exclude-newer = "2026-11-03T00:00:00Z"` kept
  the resolver below every fix version. Measured against the PyPI API on 11.12.2026: filelock
  4.2.9 came 04.11., 4.2.10 09.11., 4.2.11 17.11., 4.2.12 18.11., **4.3.0 22.11.**, 4.3.1
  23.11., 4.3.2 27.11., 4.3.3 04.12., 4.5.0 10.12.
- Why no per-package exception: the owner rule of 17.11.2026 forbids `exclude-newer-package`,
  and `tests/test_dependencies.py::exclude_newer_findings` fails on it by name. The fixed
  cut-off moved forward instead, to exactly two weeks back.
- Change (owner approval 11.12.2026):
  - `override-dependencies = ["filelock>=4.3.0"]` (was `>=4.2.1`), with the measured advisory
    facts in the comment.
  - `exclude-newer = "2026-11-27T00:00:00Z"` (was `2026-11-03T00:00:00Z`), two weeks before
    11.12.2026, with the reason in the comment.
  - `uv lock`: **one** package moved, `filelock 4.2.7 -> 4.3.1`, 106 packages resolved. No
    other direct or transitive version changed, so nothing in the measured detection stack
    (transformers, torch, spaCy, GLiNER2, PyMuPDF) moved.
  - `.planning/research/STACK.md` and `CLAUDE.md`: the compatibility table names the new floor.
- Test that had to follow: `test_the_exclude_newer_rule_fires` used a hardcoded young
  timestamp (2026-11-16), which is older than the new cut-off, so the negative control stopped
  firing (caught locally, not in CI). Both young stamps now come from the cut-off itself: one
  exactly at it (the check reads `>=`) and one a day later, so moving the cut-off again never
  silences this control.
- Proof, local, 11.12.2026:
  - `uv export --frozen ... | sed (torch +cpu strip) | uvx pip-audit --strict --disable-pip`:
    **No known vulnerabilities found** (same commands as security.yml).
  - `pytest tests/test_dependencies.py`: 14 passed.
  - `ruff check .` clean, `ruff format --check` clean, `pyright` 0 errors.
- CI proof DONE 11.12.2026: Security scans 48768717598 green (pip-audit clean over the locked
  set), Python gates 48768717720 green, and the container suite 48768717475 green with filelock
  4.3.1 in the image, on amd64 and arm64.
