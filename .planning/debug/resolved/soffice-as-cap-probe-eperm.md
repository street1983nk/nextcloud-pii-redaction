---
status: resolved
trigger: "Negativtest soffice-Adressraumgrenze ungültig (CI-Lauf 46150036977, Commit bddb6a1, Branch phase-02)"
created: 2026-11-28
resolved: 2026-11-28
---

# Debug: soffice-as-cap-probe-eperm

## Trigger (data, verbatim)

DATA_START
Negativtest soffice-Adressraumgrenze ungültig: backend/tests/probes/as_cap.py setzt resource.setrlimit(RLIMIT_AS, (268435456, 268435456)) im Produkt-Jail vor soffice und wirft auf amd64 UND arm64 "ValueError: not allowed to raise maximum limit" (EPERM), soffice startet nie (vmpeak_kb=0, soffice=exit=1). Kontrolle mit 4 GiB (4294967296) läuft im selben Jail durch (as_limit=4294967296, result=review). Test test_container_corpus.py (Zeilen ~390-450) ist trotzdem grün, weil er nur result=failed reason=render_failed erwartet. Ziel: Ursache des EPERM belegen, dann Probe so umbauen, dass der Test beweist, dass soffice selbst an der Grenze scheitert, Positivkontrolle behalten. Docker lokal nur nach RAM-Check (>= 4 GiB frei). Nichts pushen ohne Owner.
DATA_END

## Symptoms

- expected: Under RLIMIT_AS = 256 MiB, soffice starts (probe execs it) and fails because of the address space limit; the test proves exactly that (soffice ran, limit active in /proc/<pid>/limits, failure by memory).
- actual: The probe itself fails at `resource.setrlimit(resource.RLIMIT_AS, (cap, cap))` (as_cap.py line 35) with `ValueError: not allowed to raise maximum limit` (CPython maps EPERM to this text). soffice never starts: `soffice=exit=1_signal=None as_limit=- vmpeak_kb=0`. Same on amd64 and arm64.
- control: the same probe with cap 4294967296 succeeds in the same test: `SOFFICE-CAP-PROBE run=control cap=4294967296 result=review soffice=pdf as_limit=4294967296 vmpeak_kb=368928`.
- errors (CI log lines, both arches):
  - `SOFFICE-CAP-PROBE run=capped cap=268435456 result=failed reason=render_failed soffice=exit=1_signal=None as_limit=- vmpeak_kb=0 zombies=0 leftovers=-`
  - `SOFFICE-CAP-PROBE-TAIL run=capped tail=Traceback ... File <q>, line 35, in main | resource.setrlimit(resource.RLIMIT_AS, (cap, cap)) | <path> | ValueError: not allowed to raise maximum limit`
- timeline: new with plan 02-24 (commit 8e88b63, test_container_corpus.py negative test); first visible in run 46141427114 (amd64 tail) and 46150036977 (both arches).
- reproduction: sandbox.yml job "Container suite <arch>", step "Run the container tests", test `test_negative_soffice_over_a_small_cap_ends_with_a_reason_and_leaves_nothing` (backend/tests/test_container_corpus.py ~line 408). Locally: build pii-sandbox:test like sandbox.yml and run that test in the container.
- false green: the test asserts only `result == failed`, `reason == render_failed`, `soffice not in {None, "pdf"}`; a crashing probe satisfies all three.

## Initial evidence (orchestrator, 28.11.)

- backend/src/pii_redaction_backend/sandbox/jail.py `run()`: setrlimit CPU/FSIZE/NOFILE/(AS if profile.address_space)/CORE, then prctl(NO_NEW_PRIVS), landlock, seccomp_install(deny_connect), then execv.
- profiles.py: "soffice" profile has `address_space=None` (no AS limit until 02-24 measured it), wall_s=120, file_size=512 MiB, open_files=1024, deny_connect=True.
- test: `capped_command(cap)` puts `[sys.executable, "-I", as_cap.py, cap, *soffice.command(...)]` as the command; open question: does the probe run inside the jail (after seccomp/landlock) or in front of it.
- Puzzle: lowering a hard limit from RLIM_INFINITY never needs privilege in the kernel, and 4 GiB works while 256 MiB fails. Candidates: seccomp filter arg check on prlimit64/setrlimit, an existing lower hard AS limit in some layer (would contradict the control), the probe running in a different context per run, CPython/glibc path, or the traceback text being misread.
- Product relevance: plan 02-24 wants to set a real `address_space` for soffice in profiles.py; if setrlimit(AS) at small values fails in the jail, the product cap itself could break. Do NOT set the cap in profiles.py before this is resolved.

## Current Focus

reasoning_checkpoint:
  hypothesis: "The capped run fails with EPERM because capped_command wraps the already patched control command, so a second as_cap probe tries to raise the hard AS limit from 256 MiB back to 4 GiB."
  confirming_evidence:
    - "capped_command reads soffice.command at call time; the loop patches control first, capped second"
    - "Docker reproduction of probe(256 MiB) -> probe(4 GiB) through the real jail prints the identical traceback (lines 41/35, same message) and exit 1"
    - "Single probe at 256 MiB through the real jail succeeds"
    - "CI run 46167327129 (commit 625eec7, contains e790005): capped run reaches soffice on both arches, as_limit=268435456, no traceback"
  falsification_test: "A capped command built after the control patch contains exactly one probe; if CI still shows EPERM with that, the hypothesis is wrong (CI: no EPERM, hypothesis holds)"
  fix_rationale: "Wrap the real soffice.command captured once at import, so every run has exactly one probe and the cap it names"
  blind_spots: "resolved: soffice under 256 MiB aborts via C++ terminate, exit 134 (SIGABRT), product reports render_failed"
tdd_checkpoint:
  test_file: backend/tests/test_container_corpus_helpers.py
  test_name: test_the_capped_run_after_the_control_has_exactly_one_probe
  status: green (RED 7357ad0: assert 2 == 1 probes; GREEN e790005)
- next_action: none, session resolved. Open owner decision outside this session: should out-of-memory in soffice map to too_large instead of render_failed.

## Constraints

- Docker locally only if >= 4 GiB RAM free after starting Docker Desktop; never run Docker work in parallel with another session's Docker work.
- TDD: a RED test that fails on the false green first, then the fix; positive control stays.
- Gates: ruff full set, pyright basic (PYRIGHT_PYTHON_FORCE_VERSION=latest), vulture.
- Commits as street1983nk <k.cherif@outlook.de>, no "closes/fixes #N", no Claude-Session line, no Co-Authored-By.
- Never push, never comment; never `python -` or `python -c`.

## Evidence

- timestamp: 2026-11-28 (debugger)
  checked: seccomp.py denylist, jail.limits/run, profiles.py soffice, grep setrlimit/prlimit in src+tests
  found: seccomp refuses only socket domains, ten syscalls and connect, all with EACCES (never EPERM, never prlimit64/setrlimit). soffice profile sets no RLIMIT_AS. No code in src or tests lowers AS of the server/pytest process.
  implication: no product layer explains EPERM.
- timestamp: 2026-11-28
  checked: local Docker (WSL2 kernel 6.6.87, CPython 3.13.15, uid 10001, --network none), plain fork + setrlimit(AS,(cap,cap)) for 4 GiB, 256 MiB, 64 MiB
  found: all ok, start limits (-1,-1)
  implication: kernel/CPython lower AS without privilege as expected.
- timestamp: 2026-11-28
  checked: the real jail (backend/src mounted, profile soffice, Landlock + seccomp + deny_connect) in front of a probe that prints getrlimit and sets AS
  found: 4 GiB, 256 MiB, 64 MiB all ok, probe-before (-1,-1)
  implication: jail layers do not cause EPERM locally; difference must be in the CI context or in how the test reaches the probe.
- timestamp: 2026-11-28
  checked: CI runner kernels (docker info in both job logs) and the probe VmSize locally
  found: amd64 7.0.0-1018-aws, arm64 7.0.0-1020-azure (local WSL 6.6); probe python VmSize 14.8 MB, far below 256 MiB
  implication: a kernel-7.0 "below current usage" rule would not explain 256 MiB; kernel theory parked.
- timestamp: 2026-11-28
  checked: backend/tests/test_container_corpus.py capped_command() and the loop of the negative test
  found: capped_command reads `original = soffice.command` when it is called. The loop calls monkeypatch.setattr(soffice, "command", capped_command(cap)) for control first, then for capped; at the second call soffice.command is already the control wrapper. The capped command is therefore [python -I as_cap.py 268435456 python -I as_cap.py 4294967296 /usr/bin/soffice ...]: the outer probe lowers AS to 256 MiB, the inner probe then tries to RAISE it to 4 GiB -> EPERM.
  implication: a test-harness bug, not the kernel, not the jail, not the product cap path.
- timestamp: 2026-11-28
  checked: reproduction in Docker through the real jail (profile soffice): as_cap.py 268435456 -> as_cap.py 4294967296 -> /bin/true
  found: exactly the CI traceback: line 41 <module>, line 35 main, resource.setrlimit(...), "ValueError: not allowed to raise maximum limit", exit 1
  implication: root cause confirmed by direct reproduction of the CI output.
- timestamp: 2026-11-28 (owner CI verification, data)
  checked: CI run 46167327129 (sandbox.yml, commit 625eec7 on phase-02, contains fix e790005), Container suite amd64 (success, 37 min) and arm64 (success, 56 min)
  found: amd64 control `result=review soffice=pdf as_limit=4294967296 vmpeak_kb=368924`; amd64 capped `result=failed reason=render_failed soffice=exit=134_signal=None as_limit=268435456 vmpeak_kb=246076 zombies=0 leftovers=-`; arm64 control `result=review soffice=pdf as_limit=4294967296 vmpeak_kb=373608`; arm64 capped `result=failed reason=render_failed soffice=exit=134_signal=None as_limit=268435456 vmpeak_kb=250748 zombies=0 leftovers=-`. Capped tail on both arches: no Traceback, no "not allowed to raise maximum limit"; dconf/Fontconfig noise and "terminate called" (C++ abort, exit 134 = 128+SIGABRT).
  implication: fix verified on kernel 7.0 runners; soffice ran with the limit active (sampled from /proc), peaked just under the cap and aborted. Positive control intact.

## Eliminated

- hypothesis: seccomp filter refuses prlimit64/setrlimit
  evidence: denylist has no rlimit call and answers EACCES only, never EPERM
  timestamp: 2026-11-28
- hypothesis: a jail layer or profile sets a lower hard RLIMIT_AS before the probe
  evidence: soffice profile address_space=None; real jail locally lowers to 256/64 MiB fine; corpus run shows soffice.bin unlimited
  timestamp: 2026-11-28
- hypothesis: kernel 7.0 on the runners refuses AS below current usage
  evidence: not needed; probe VmSize 14.8 MB; the CI traceback is reproduced exactly on kernel 6.6 by the double probe; CI 46167327129 on kernel 7.0 lowers to 256 MiB fine
  timestamp: 2026-11-28

## Resolution

root_cause: Test harness, not product. capped_command() in backend/tests/test_container_corpus.py captured `original = soffice.command` at call time. The negative test patches soffice.command for the control run (4 GiB) and then calls capped_command again for the capped run, so the capped command was probe(256 MiB) -> probe(4 GiB) -> soffice. The inner probe tried to raise the hard RLIMIT_AS from 256 MiB to 4 GiB; the kernel answers EPERM, CPython maps that to "ValueError: not allowed to raise maximum limit", exit 1, soffice never ran. The old asserts (failed, render_failed, soffice not None/pdf) accepted this crash.
fix: capped_command wraps PRODUCT_COMMAND, soffice.command taken once at import. RED adds a helper test (one probe after sequential patching) and container asserts: no Traceback / EPERM text in the capped tail, sampled as_limit only - or the cap. Commits 7357ad0 (RED), e790005 (GREEN), pushed by the owner to phase-02.
verification: helper test RED (2 probes) -> GREEN; full local suite 1632 passed, 74 skipped; ruff check + format, pyright (latest) 0 errors, vulture clean; Docker repro of the double probe. CI run 46167327129 (commit 625eec7): Container suite amd64 and arm64 green; capped run reaches soffice with as_limit=268435456, soffice aborts (exit 134, C++ terminate) at vmpeak about 246 to 251 MB, product reports render_failed, zombies=0, leftovers none; control unchanged (review, pdf). Human verification confirmed by owner.
open_outside_session: product question whether soffice out-of-memory should map to too_large instead of render_failed (owner decision; not part of this session). Setting a real address_space in profiles.py remains plan 02-24 work.
files_changed: [backend/tests/test_container_corpus.py, backend/tests/test_container_corpus_helpers.py]
