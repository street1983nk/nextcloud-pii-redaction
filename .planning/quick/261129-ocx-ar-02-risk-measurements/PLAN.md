---
quick_id: 261129-ocx
type: execute
date: 2026-11-29
files_modified:
  - backend/src/pii_redaction_backend/sandbox/seccomp.py
  - backend/tests/test_jail_container.py (or a new backend/tests/test_container_ar_risks.py)
  - backend/tests/test_jail_container_helpers.py (or a new helper test file)
  - .github/workflows/sandbox.yml (only if a new log line must be collected)
  - .planning/STATE.md
must_haves:
  truths:
    - "seccomp.py docstring matches profiles.py: every profile has deny_connect (no 'detect and ocr keep connect()')"
    - "AR-02-03: a container test measures whether a jailed child of every profile can signal the server process and the frpc process (kill(pid, 0) and kill(pid, SIGTERM)); logs one line per profile with errno; the server and frpc are alive afterwards"
    - "AR-02-01: a container test starts a fork flood inside the jail (soffice profile and detect profile), measures the peak number of processes of uid 10001, proves the group kill and the time cap reap all of them (0 zombies, 0 leftovers), the server stays responsive, and logs the peak"
    - "AR-02-09: a container test produces a real exit 71 (a layer offered but not loadable) through the real jail entry point, without a new product switch, and proves: job state render_failed, probe in state jail failed, /status reports jail failed, the log has 'jail layer failed' without a path or content"
    - "AR-02-17: a container test drives soffice into RLIMIT_AS while several threads are busy and records which job state results (render_failed or render_timeout), with the elapsed time"
    - "Every measurement prints one greppable line (AR-MEASURE ar=<id> ...) so the values can go into 02-MEASUREMENTS.json after CI"
---

# Quick 261129-ocx: measurements for open accepted risks (part A)

## Why

The owner rule "Risiko immer nachgehen" says that a risk is only presented for acceptance with a measured value. 02-ACCEPTED-RISKS.md (commit 8744416) has "Messwert fehlt" in AR-02-01, AR-02-03, AR-02-09 and AR-02-17. Part B (SVG and EMF bomb, detect memory flood) and part C (host without seccomp or Landlock, admin hint for Landlock ABI below 6) follow in their own quicks.

## Tasks

1. Fix the stale docstring in backend/src/pii_redaction_backend/sandbox/seccomp.py lines 19 to 21 (read profiles.py lines 117 to 126 first). There is no behaviour change. If a test pins docstring wording, change it accordingly.
2. Write the container tests (marker `container`, skipped outside the container exactly like the existing tests in test_jail_container.py, using the existing helpers and the jail entry point the product uses).
   - Signals (AR-02-03): from a jailed child of each of the 6 profiles, send kill(server_pid, 0) and kill(frpc_pid, 0) first. If those succeed, send SIGTERM to a decoy process of the same uid that the test owns, never to the real server. Assert the measured errno for ABI >= 6 (expected EPERM from Landlock signal scoping). The test must never kill the real server or frpc. Log `AR-MEASURE ar=AR-02-03 profile=<p> target=<server|frpc> errno=<name>`.
   - Fork flood (AR-02-01): a jailed child forks in a loop up to a hard upper bound that the test sets (for example 2000 processes, never unbounded), each child sleeping. Measure the peak process count of the jail uid, then let the product's time cap or group kill end it. Assert 0 leftovers and 0 zombies afterwards, and that a /heartbeat or ping of the server answers during the flood. Log `AR-MEASURE ar=AR-02-01 profile=<p> peak=<n> reaped=<bool> elapsed_ms=<n>`.
   - Exit 71 (AR-02-09): find a real, product-reachable way to make an offered layer fail to load inside the container. Candidates: a seccomp filter that the kernel rejects, or a Landlock ruleset with a path that cannot be opened. Use only test code; do not add a product switch or environment variable. If no such way exists without a product change, stop and report this instead of inventing one. Assert ChildFailed(71) -> render_failed -> mark_jail_failed -> /status jail failed -> log "jail layer failed" with no path. Reset the probe state after the test so later tests are not affected. Log `AR-MEASURE ar=AR-02-09 exit=71 status=<..> job=<..>`.
   - OOM with several threads (AR-02-17): run soffice under the real profile but with a lowered RLIMIT_AS (as soffice_cap_probe does, 256 MiB) on a document that keeps several threads busy (reuse the 300-page DOCX of the existing tests). Record the resulting job state and elapsed time. Log `AR-MEASURE ar=AR-02-17 state=<..> elapsed_s=<..> exit=<..>`. Do not assert a fixed state; assert only that the state is one of render_failed or render_timeout and that there are no leftovers.
3. Add host-side helper tests (not container) for any pure parsing or helper logic, with a self test per rule, as in test_jail_container_helpers.py.
4. If sandbox.yml must collect the AR-MEASURE lines into the artifact, extend the existing collection step and pin it in test_workflows.py. Prefer reusing the existing measurement path.
5. Gates: ruff check and format, pyright with PYRIGHT_PYTHON_FORCE_VERSION=latest, vulture, full pytest (container tests skip locally). All green.

## Rules

- Edit and Write only, and no Docker locally. The proof runs in CI after the owner's push.
- Commits as street1983nk <k.cherif@outlook.de> (test, fix or docs): no closes words, no Claude-Session or Co-Authored-By lines.
- No push. Do not write SUMMARY.md.
- Add the STATE.md quick table row for 261129-ocx.
- Do not touch .planning/debug/.
- Never `python -` or `python -c`. Test corpora never in the repo.
