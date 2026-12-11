---
quick_id: 261129-rgg
date: 2026-11-29
commits: [4a1f7f3, e6a8c99, 9e60410]
status: done, pushed 11.12.2026, CI proof green (run 48768717475)
---

# Quick 261129-rgg: jailed children can no longer leave their process group

- Finding: in run 46288391893 (794f015), 3 of 3 setsid children escaped the group kill on amd64 and on arm64.
- Fix: seccomp `DENIED_GROUP_SYSCALLS = ("setsid", "setpgid")` with EPERM in every profile.
  - The only legitimate setsid is `start_new_session=True` in workers/child.py:256. It runs in the forked child before exec of the jail, and the jail installs seccomp later.
  - An AST test proves that jail.py never calls setsid or setpgid itself.
- Tests:
  - The filter rules are checked in every profile.
  - A real filter on Linux shows ok before and EPERM after.
  - The container test now asserts setsid_errno = setpgid_errno = EPERM, escaped = 0 and ended_by_test = 0.
- Measurements: 02-MEASUREMENTS.json has the new key `ar_measure_794f015` (50 records).
- 02-ACCEPTED-RISKS.md: AR-02-01, 03, 09 and 17 now carry the measured values.
- Gates: ruff and format clean, pyright 0, vulture clean, pytest 1979 passed and 95 skipped.
- Open:
  - CI proof DONE 11.12.2026 (run 48768717475, sha f34a52d, both architectures): the setsid line shows escaped=0 with setsid_errno=EPERM and setpgid_errno=EPERM for detect and soffice, and the whole container suite is green, so soffice and oosplash need no setsid.
  - Hosts without seccomp can still escape (AR-02-02).
