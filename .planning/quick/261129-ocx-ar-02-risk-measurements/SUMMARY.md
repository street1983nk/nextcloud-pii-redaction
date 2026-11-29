---
quick_id: 261129-ocx
phase: quick-261129-ocx
plan: 01
type: execute
date: 2026-11-29
key-files:
  created:
    - backend/tests/test_container_ar_risks.py
    - backend/tests/test_container_ar_risks_helpers.py
    - backend/tests/probes/signals.py
    - backend/tests/probes/fork_flood.py
  modified:
    - backend/src/pii_redaction_backend/sandbox/seccomp.py
    - backend/src/pii_redaction_backend/sandbox/jail.py
    - backend/tests/product_path.py
    - .planning/STATE.md
commits:
  fix: 41ba6bd
  test_red: 0a5d63b
  test_green: 6eb5974
  docs: 75b05d0
status: done, push pending, CI proof pending
---

# Quick 261129-ocx: measurements for open accepted risks (part A)

Container tests for AR-02-01, AR-02-03, AR-02-09 and AR-02-17 of 02-ACCEPTED-RISKS.md (commit 8744416), plus the stale docstrings.

## Changes

- Docstrings only (41ba6bd): `seccomp.py` and step 4 of `jail.py` now say `deny_connect` applies to every profile. There is no behaviour change.
- AR-02-03 signals: from each of the 6 profiles, signal 0 goes to the server (PID 1) and to frpc, and SIGTERM goes only to a decoy owned by the test.
  - Controls: the unjailed test process and the probe signalling itself.
  - Asserted from Landlock ABI 6 on: EPERM.
- AR-02-01 fork flood: 1000 children in the detect and soffice profiles, with the probe capped at 2000.
  - Measured: the peak group size and the heartbeat during the flood.
  - Asserted: the group is empty afterwards and there are 0 zombies.
  - Added beyond the plan: a setsid variant. 3 children leave the process group, and the test records whether they survive the group kill.
- AR-02-09 real exit 71, with no product change:
  - Trigger: a Landlock read rule for a path under a mode-000 folder.
  - Chain asserted: render_failed -> mark_jail_failed -> /status jail failed -> one log line "jail layer failed" with no path.
  - Limit: /status is served by the real route handler inside the test process, and the real server stays at ok.
- AR-02-17 OOM with threads: soffice at a 256 MiB cap (state must be render_failed or render_timeout) and at 352 MiB (measured only), with sampling of threads and running threads.
  - Caveat: this document probably aborts during start-up, so the multi-core corner may not show.
- Every measurement writes an `AR-MEASURE ar=...` line and a key in measurements.json (ar_02_03_signals_*, ar_02_01_flood_*, ar_02_01_setsid_*, ar_02_09_exit_71, ar_02_17_oom_*). sandbox.yml is unchanged.

## Gates

- ruff check and format clean.
- pyright latest: 0 errors.
- vulture clean.
- Full pytest: 1967 passed, 94 skipped. The container tests skip locally.

## Open

The container tests run for the first time in sandbox.yml after the owner's push. The measured values then go into 02-MEASUREMENTS.json and into AR-02-01, 03, 09 and 17.
