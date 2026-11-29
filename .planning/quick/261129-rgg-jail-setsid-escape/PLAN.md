---
quick_id: 261129-rgg
type: execute
date: 2026-11-29
must_haves:
  truths:
    - "A jailed child can no longer leave the process group of its job: setsid() and setpgid() to another group fail with EPERM in every profile (seccomp), or the job end reaps every descendant even after setsid"
    - "The setsid variant of AR-02-01 asserts escaped=0 (was 3 of 3 on amd64 and arm64, run 46288391893, sha 794f015)"
    - "soffice, detect, ocr, render, sanitize and precheck still work: the full container suite (corpus_jail 47/47, lo_network, soffice tests) stays green"
    - "02-MEASUREMENTS.json gets the AR-MEASURE values of run 46288391893 (keys ar_02_*), and 02-ACCEPTED-RISKS.md AR-02-01, 03, 09, 17 get the measured values"
---

# Quick 261129-rgg: jailed children escape the group kill with setsid

## Evidence

In run 46288391893 (794f015), on amd64 and arm64:
- `AR-MEASURE ar=AR-02-01 variant=setsid profile=detect|soffice children=3 escaped=3 ended_by_test=3`
- So a child that calls setsid() survives the product's group kill and keeps running until something else ends it. Today only the test ends it.
- The plain fork flood works: 1000 forked, peak 1001, reaped, 0 zombies, heartbeat 5 to 11 ms, about 20.2 s.

## Tasks

1. Read sandbox/seccomp.py, jail.py, profiles.py, the group-kill code (the runner or killer), tests/test_container_ar_risks.py and tests/probes/fork_flood.py.
   - Check whether soffice, oosplash, tesseract or Python calls setsid or setpgid on its normal path. Look at the source and strace notes if the repo has any.
   - Do not guess: if this is unknown, make the container tests the proof.
2. Preferred fix: in the seccomp filter of every profile, deny setsid and setpgid (and setpgrp, if that is a separate syscall on arm64 or amd64) with EPERM.
   - Check whether the jail itself calls setsid or setpgid BEFORE the filter is loaded. That call must stay before the filter.
   - Second line, optional but recommended: at job end, also kill every process of the job that was started after the job began and is a descendant of the job leader. Do this only if it can be done without touching other jobs or the server.
   - If the seccomp deny breaks a profile in a way you can prove, use the descendant kill for that profile only and document why.
3. Tests:
   - Host-side contract tests (RED first): the seccomp spec of every profile contains the setsid and setpgid denies.
   - Change the container test so that the setsid variant asserts `escaped=0`, and the probe records the errno of setsid (expect EPERM).
   - Keep the AR-MEASURE line and add `setsid_errno=<name>`.
4. Record the measurements of run 46288391893 in .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json as a new top-level key `ar_measure_794f015` with arrays per arch. The values must come exactly from the log in C:/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad/sbx794.log (lines with `AR-MEASURE`). Write a parser script file; never use `python -c`.
5. Update 02-ACCEPTED-RISKS.md:
   - AR-02-03: measured EPERM for server, frpc and decoy in all 6 profiles at ABI 8 on both arches. The rest risk applies only to hosts with ABI < 6, and the admin hint is still missing (part C).
   - AR-02-09: measured, real exit 71 on both arches, with the chain and `server_jail=ok`.
   - AR-02-17: measured at 256 and 352 MiB, render_failed in 1.2 to 1.7 s at start-up (exit 134). The multi-core corner was not reached, so `Messwert: fehlt` stays for that corner.
   - AR-02-01: the flood numbers, the setsid finding, and "fixed by quick 261129-rgg, proof in CI pending".
   - Keep "Owner-Entscheid: offen". German prose with real umlauts, no U+2013 or U+2014.
6. Gates: ruff check and format, pyright with PYRIGHT_PYTHON_FORCE_VERSION=latest, vulture, full pytest. All green.

## Rules

- Edit and Write only, no Docker locally.
- Commits are atomic (test, fix, docs), with author and committer street1983nk <k.cherif@outlook.de>. No closes words, no Claude-Session or Co-Authored-By lines.
- No push. Do not write SUMMARY.md.
- Add the STATE.md quick table row for 261129-rgg.
- Do not touch .planning/debug/.
- Never `python -` or `python -c`.
