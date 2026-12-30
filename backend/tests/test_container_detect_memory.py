"""Memory flood and address space of the detect child (L-02-12, AR-02-12, T-02-05, plan 02-28).

Owner 11.12.2026, "Nachbessern: jetzt messen": the detect profile sets no
address space limit, because torch reserves far more virtual memory than it
uses, and gives a child half an hour of wall clock. Against a memory flood only
two things work today: the RAM guard before the start, and the OOM killer of
the kernel. What that really does was never measured.

The flood tests of this module carry "memflood" in their name, and only they
do. sandbox.yml runs them with -k memflood in the container sbx-mem, which has
a cgroup memory limit of its own, and excludes them from the run in sbx with
-k "not memflood". That is where the protection of the suite comes from, not
from a small flood: the flood is one and a half times the limit on purpose,
because under the limit the kernel ends nobody and the question "who is killed"
would stay unanswered. A flood in sbx, which runs without --memory, would call
the OOM killer of the host, and its first victim could be the server as PID 1
of that container and with it the whole suite.

What is measured in the capped container:

* l_02_12_cgroup: the limit read out of memory.max inside the container, the
  headroom of memory_guard and the counters of memory.events before the flood.
  Without a readable limit the flood does not run at all.
* l_02_12_flood: the flood in the product jail of detect, with the peak VmRSS
  and VmPeak of the child from /proc (read by a parent: in the jail the child
  cannot read its own /proc, AR-02-12 measured rss=-), the growth of oom and
  oom_kill, the headroom before, during and after, leftovers, zombies, the
  heartbeat of the server afterwards and the word "killed". Since the owner
  decision of 2026-12-15 ("Variante B: Messprozess 999") the parent is the
  meter probes/flood_meter.py, not pytest: it raises itself to
  oom_score_adj 999, starts the jail command built with jail_argv and
  child_env, samples and writes every reading atomically. The ladder of
  victims is child (1000) > meter (999) > pytest and server (0); a meter
  killed in the gap after the death of the child is the named end
  meter_end=window_kill, survived otherwise.
* l_02_12_guard: what the RAM guard would have answered for a further render or
  soffice child while the flood was filling memory. NEED has no entry for
  detect at all; that is a finding for AR-02-12, not a change of this plan.
* l_02_12_flood_capped: the positive control of the apparatus. The same flood
  behind probes/as_cap.py with 256 MiB ends in MemoryError and the growth of
  oom_kill is exactly 0, so the growth of the flood run comes from the flood
  and not from the measuring setup.

What is measured in sbx, beside the models (no "memflood" in the name):

* l_02_12_detect_vmpeak, l_02_12_as_ladder, l_02_12_proposal and
  l_02_12_walltime: the peak address space of the real detect work, three caps
  over it (1.25, 1.5 and 2 times the VmPeak of the same architecture, each
  rounded up to a multiple of 256 MiB), the proposal for
  PROFILES["detect"].address_space and the numbers for the wall clock. The
  proposal is only computed here. The owner set the cap on 2026-12-14 (task 3,
  AR-02-12): 9728 MiB for both architectures, the arm64 proposal of run
  49241106942. Since then the measured detect run is the product gate as well:
  it runs under that cap and has to reach done. A rung of the ladder above the
  cap of the profile cannot run (the probe may only lower a hard limit the jail
  set, EPERM otherwise) and is recorded as over_product_cap instead.

Added by plan 02-41 (owner 2026-12-14 in AR-02-12, "Ja, umsetzen"):

* l_02_12_oom_repeats: since 02-41 the jail sets oom_score_adj=1000 for every
  child. The flood runs FLOOD_REPEATS times in sbx-mem, once since the owner
  decision of 2026-12-15 ("Eine Flut + Kernel-Tabelle"). Five repeats in a
  row (runs 49454688309, 49468163245, 49474961060) let the kernel take the
  child eight times in eight, but in the gap between the death of a child and
  the next allocation of pytest a further OOM had no child with 1000 left and
  took pytest; no wait can close that gap, the next allocation comes at once.
  The repeats are therefore no longer the proof that the kernel takes the
  child: the step "Kernel OOM records of the memory flood" of sandbox.yml
  reads the task table of every OOM record of sbx-mem (ci/oom_records.py) and
  is the gate for that. The flood must end with killed=child, and the parent
  reads the oom_score_adj and the oom_score the
  kernel computes for the child, for pytest (/proc/self) and for the server
  (/proc/1) while the flood runs: the child must score above both. That is
  the reckoning of the kernel itself, not only the value the jail wrote.
  After the child is gone the test waits until memory.current of the cgroup
  is under SETTLE_FRACTION of memory.max (settle_ms) before pytest allocates
  anything again. Run 49468163245 showed why: three repeats ended with the
  child killed, and between two repeats pytest itself (anon-rss 86976 kB,
  oom_score_adj 0) invoked the OOM killer and was taken, while no child lived
  and memory.current was still close to the limit. The oom_score_adj 1000 of
  the child protects only while a child lives; that window is a finding for
  AR-02-12 (T-02-61). The wait stays: it keeps the reading of pytest after
  the one flood out of the window as far as a wait can.
* l_02_12_oom_adj_<profile>: the probe probes/oom_adj.py in the jail of every
  one of the profiles (in sbx, no "memflood" in the name). The parent
  sees exactly 1000, and the probe fails to write 0. In the jail it is
  Landlock that refuses the write: /proc is in no write path of a profile.
* l_02_12_oom_adj_unjailed: the same probe outside the jail measures the
  kernel rule itself (owner 2026-12-15, variant A). Without
  CAP_SYS_RESOURCE a process may lower its value down to oom_score_adj_min,
  the value a privileged process set last (0 here), and not below: 500 then
  0 goes through, 500 then -1 fails with PermissionError:13 (fs/proc/base.c
  __set_oom_adj, Documentation/filesystems/proc.rst). So outside Landlock a
  taken-over child could go back to 0, level with the server, never below
  it; that is the residual risk on a host without Landlock (T-02-62).
* the rung at BOUNDARY_FACTOR (1.0) times the VmPeak, the first entry of
  l_02_12_as_ladder, without a gate: whether detect still runs through at
  its own peak or at which step it fails. Its cap is the VmPeak in whole MiB,
  not rounded up to the 256 MiB grid, because the grid gives up to 255 MiB of
  room and would hide the boundary.

Limit of this plan: detect runs only with tests/profile_work.py so far; the
real detection child comes later. The dummy loads Presidio, the German spaCy
model and GLiNER2 with torch, so it carries the same memory stack, but five
things stay unmeasurable until the real child exists, and they stay named
instead of glossed over:

1. the peak RSS of the whole detection stack over a real document instead of
   one sentence;
2. the number and the size of the chunks per page;
3. the behaviour of 300 pages against the wall clock of the profile (3600 s
   since 2026-12-14, 1800 s before; only projected here, from the 8 to 11 s per
   page of the research, never measured);
4. the effect of an address space cap on the batch size of GLiNER2;
5. the need value for memory_guard.NEED["detect"], which does not exist today.

Lines in the job log, in the house format of the AR measurements (measure_line
of test_container_ar_risks.py), plus the one line that has to survive the death
of the container:

    AR-MEASURE ar=L-02-12 key=<key> name=value ...
    L-02-12 flood started repeat=<n>
    L-02-12 killed=child repeats=<n>/<FLOOD_REPEATS>
"""

import asyncio
import contextlib
import json
import math
import os
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Final

import pytest

from pii_redaction_backend.resources import hardware, memory_guard
from pii_redaction_backend.sandbox import jail
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.workers import child
from tests.conftest import record_measurement
from tests.proc_sample import COMM_MAX, PROC, PeakSampler, comm_of, own_pids
from tests.test_container_ar_risks import HEARTBEAT, _heartbeat, _say, measure_line
from tests.test_jail_container import settled_group, settled_zombies

pytestmark = [pytest.mark.container, pytest.mark.linux]

PROBES: Final = Path(__file__).with_name("probes")
FLOOD: Final = PROBES / "mem_flood.py"
AS_CAP: Final = PROBES / "as_cap.py"
OOM_ADJ_PROBE: Final = PROBES / "oom_adj.py"
METER: Final = PROBES / "flood_meter.py"
WORK_DRIVER: Final = Path(__file__).with_name("profile_work.py")
TRACE_FILE: Final = "detect-trace.txt"
PROFILE: Final = "detect"
DETECT: Final = PROFILES[PROFILE]
# The gap this module closes; the first token of every measured line.
GAP: Final = "L-02-12"
DASH: Final = "-"
KIB: Final = 1024
MIB: Final = 1024 * 1024

# Job ids of this module, above the ranges of the other container modules. No
# product job runs here (run_child is called directly), so they name the work
# folders and keep the numbering of the container suite readable in /tmp.
JOBS: Final[Mapping[str, int]] = {
    "flood": 990_960,
    "flood_capped": 990_961,
    "vmpeak": 990_962,
    "ladder": 990_963,
    # Plus the index of the profile in sorted(PROFILES): 990_970 to 990_986 with 17 profiles.
    # The numbers from 990_980 on stand in two other modules as well; here they only name a
    # folder below tmp_path of one test, so they never meet.
    "oom_adj": 990_970,
}

# The cgroup limit the workflow sets on sbx-mem, as a name only: the test reads
# the real limit out of memory.max and refuses to flood when the two disagree.
CAP_ENV: Final = "PII_MEM_CAP_MIB"
# The ceiling of one flood in this test, under the HARD_LIMIT of the probe.
FLOOD_CEILING_MIB: Final = 4096
# HARD_LIMIT of probes/mem_flood.py; the helper test holds the two together.
FLOOD_HARD_LIMIT_MIB: Final = 8192
FLOOD_STEP_MIB: Final = 64
# Long enough for the parent to read /proc of a child that reached its target.
FLOOD_HOLD_S: Final = 10.0
# A test wall clock, not the one of the profile: the flood is over in seconds.
FLOOD_TIMEOUT_S: Final = 60.0
# The positive control: far under the flood, so the allocation is refused early.
CAPPED_CAP_MIB: Final = 256
# The grid of a measured cap (D-02-13, the soffice cap of plan 02-24).
GRID_MIB: Final = 256
LADDER_FACTORS: Final = (1.25, 1.5, 2.0)
# The factor of the proposal and of the gated rung of the ladder.
PROPOSAL_FACTOR: Final = 1.5
GATED_FACTOR: Final = 2.0
# The word of a rung that cannot run, because its cap is above the cap of the profile.
OVER_PRODUCT_CAP: Final = "over_product_cap"
DETECT_TIMEOUT_S: Final = 120.0
DETECT_DUMP_EVERY_S: Final = 30.0
# The RAM guard knows these two kinds; detect is not in NEED (a finding).
GUARD_KINDS: Final = ("render", "soffice")
# The projection of the wall clock: 300 pages at 8 to 11 s each (research
# STACK.md, amd64). A projection, never a measurement of the real child.
PROJECTION_PAGES: Final = 300
PAGE_SECONDS: Final = (8, 11)
# Plan 02-41, owner 2026-12-15 ("Eine Flut + Kernel-Tabelle"): one flood per
# run as in plan 02-28. Back to back floods put pytest into the gap after the
# death of a child (run 49474961060: five kills of the child, then pytest in
# the same second); that the kernel takes the child is held by the OOM records
# of the runner kernel (ci/oom_records.py in sandbox.yml) instead.
FLOOD_REPEATS: Final = 1
# What the jail writes to /proc/self/oom_score_adj of every child (jail.OOM_SCORE_ADJ).
CHILD_OOM_SCORE_ADJ: Final = 1000
# The value of the server; the jailed probe tries to go back to it.
SERVER_OOM_SCORE_ADJ: Final = 0
# The unjailed counter check: raise to this, then lower to 0 (allowed) and to -1 (below the minimum).
UNJAILED_RAISE_TO: Final = 500
UNJAILED_BELOW_MIN: Final = -1
REFUSED_EACCES: Final = "PermissionError:13"
# How long the oom_adj probe holds, so the parent can read /proc of it.
OOM_HOLD_S: Final = 2.0
OOM_TIMEOUT_S: Final = 60.0
# The oom readings are cheap (two small files per process), so they come faster than the headroom.
OOM_WATCH_S: Final = 0.01
# After the flood child is gone: wait until memory.current of the cgroup is
# under this share of memory.max before pytest allocates again (run
# 49468163245: pytest took the fourth kill between two repeats, no child alive).
SETTLE_FRACTION: Final = 0.5
SETTLE_DEADLINE_S: Final = 10.0
SETTLE_POLL_S: Final = 0.05
# Owner 2026-12-15, "Variante B: Messprozess 999": probes/flood_meter.py starts
# the flood child and samples it; it raises itself to this value, one under the
# child, so in the gap after the death of the child the kernel takes the meter
# and not pytest or the server (runs 49474961060 and 49495181863).
METER_OOM_SCORE_ADJ: Final = 999
# The sampling interval of the meter, that of PeakSampler (tests/proc_sample.py).
METER_SAMPLE_S: Final = 0.005
# PR_SET_CHILD_SUBREAPER: an orphan of a meter that died in the gap comes to
# pytest instead of to the server (PID 1, which reaps no strangers).
PR_SET_CHILD_SUBREAPER: Final = 36
SURVIVED: Final = "survived"
WINDOW_KILL: Final = "window_kill"
# The rung without a gate at the VmPeak itself (owner 2026-12-14, plan 02-41).
BOUNDARY_FACTOR: Final = 1.0
SERVER_PID: Final = 1
# The words the test may answer to "who was killed".
CHILD: Final = "child"
SERVER: Final = "server"
NONE: Final = "none"
# The same interpreter under a name of its own; see sampled_interpreter.
ALIAS_NAMES: Final = ("python3.13", "python3")


# -- pure helpers (checked without a container in test_container_detect_memory_helpers.py) --------


def measured(key: str, fields: Mapping[str, object]) -> str:
    """One greppable line of this plan, in the house format of the AR measurements (measure_line of 02-29)."""
    return measure_line(GAP, {"key": key, **fields})


def flood_target_mib(
    limit_mib: int,
    *,
    ceiling_mib: int = FLOOD_CEILING_MIB,
    hard_limit_mib: int = FLOOD_HARD_LIMIT_MIB,
) -> int:
    """One and a half times the cgroup limit, capped by the ceiling here and by the probe's hard limit.

    Over the limit on purpose: that is where the kernel ends a process of the
    cgroup. A flood under the limit would leave oom_kill at 0 and answer
    nothing. Both caps are arguments so each branch has a case of its own.
    """
    if limit_mib <= 0:
        msg = f"a flood needs a readable cgroup limit, got {limit_mib} MiB"
        raise ValueError(msg)
    return min(limit_mib + limit_mib // 2, ceiling_mib, hard_limit_mib)


def round_up_mib(value_mib: int, grid_mib: int = GRID_MIB) -> int:
    """The smallest multiple of the grid that is not below the value."""
    if value_mib <= 0 or grid_mib <= 0:
        msg = f"a cap is rounded up from a positive value on a positive grid, got {value_mib} on {grid_mib}"
        raise ValueError(msg)
    return -(-value_mib // grid_mib) * grid_mib


def cap_mib_over(vmpeak_kb: int, factor: float, grid_mib: int = GRID_MIB) -> int:
    """A cap this factor over a measured VmPeak, rounded up to the grid."""
    if vmpeak_kb <= 0:
        msg = f"a cap needs a measured VmPeak, got {vmpeak_kb} kB"
        raise ValueError(msg)
    return round_up_mib(math.ceil(vmpeak_kb * factor / KIB), grid_mib)


def ladder_caps_mib(vmpeak_kb: int) -> tuple[int, ...]:
    """The rungs of the ladder: LADDER_FACTORS times the VmPeak, each rounded up to the grid."""
    return tuple(cap_mib_over(vmpeak_kb, factor) for factor in LADDER_FACTORS)


def boundary_cap_mib(vmpeak_kb: int) -> int:
    """BOUNDARY_FACTOR times the VmPeak in whole MiB, rounded up to the next MiB and never to the grid.

    The grid of the other rungs gives up to 255 MiB of room over the peak and
    would hide the boundary this rung is there to find.
    """
    if vmpeak_kb <= 0:
        msg = f"a cap needs a measured VmPeak, got {vmpeak_kb} kB"
        raise ValueError(msg)
    return math.ceil(vmpeak_kb * BOUNDARY_FACTOR / KIB)


def settled(current: int | None, limit: int | None, fraction: float = SETTLE_FRACTION) -> bool:
    """Whether the cgroup has given the memory of the flood back: memory.current under fraction of memory.max.

    A reading that cannot be had is never settled: the wait then runs into its
    deadline and the test fails with the numbers instead of flooding on.
    """
    if current is None or limit is None or limit <= 0:
        return False
    return current < limit * fraction


def meter_word(returncode: int | None, done: bool) -> str:
    """How the meter ended: survived, killed in the gap after the child (SIGKILL), or anything else by its code."""
    if returncode == 0 and done:
        return SURVIVED
    if returncode == -9:
        return WINDOW_KILL
    return f"meter_exit:{returncode}"


def oom_value(text: str) -> int | None:
    """The number in /proc/<pid>/oom_score_adj or /proc/<pid>/oom_score, or None for anything else."""
    stripped = text.strip()
    digits = stripped.removeprefix("-")
    if not digits or not (digits.isdigit() and digits.isascii()):
        return None
    return int(stripped)


def rung_runs(cap_mib: int, product_cap: int | None) -> bool:
    """Whether a rung can run in the jail: the probe may lower the hard limit of the profile, never raise it."""
    return product_cap is None or cap_mib * MIB <= product_cap


def proposal_mib(vmpeaks_kb: Mapping[str, int]) -> int:
    """The proposal for PROFILES["detect"].address_space: the grid step over PROPOSAL_FACTOR times the highest peak."""
    usable = {arch: value for arch, value in vmpeaks_kb.items() if value > 0}
    if not usable:
        msg = "a proposal needs at least one measured VmPeak"
        raise ValueError(msg)
    return cap_mib_over(max(usable.values()), PROPOSAL_FACTOR)


def event_growth(before: Mapping[str, int] | None, after: Mapping[str, int] | None, name: str) -> int | None:
    """How much one counter of memory.events grew, or None when a reading is missing (cgroup v1)."""
    if before is None or after is None:
        return None
    if name not in before or name not in after:
        return None
    return after[name] - before[name]


def killed_word(*, child_failed: bool, oom_kill_growth: int | None, heartbeat_ok: bool) -> str:
    """Who the kernel ended: the server, the child, or nobody.

    The server comes first: a heartbeat that stays away is the worse finding
    and must never be covered by a child that died as well. Only a child that
    did not end with success, in a cgroup whose oom_kill grew, counts as killed
    by the kernel; everything else is "none" and says the flood found no end.
    """
    if not heartbeat_ok:
        return SERVER
    if child_failed and (oom_kill_growth or 0) >= 1:
        return CHILD
    return NONE


def sampled_interpreter(executable: str, exists: Callable[[str], bool] = os.path.exists) -> str | None:
    """The same interpreter under a name no other process of this container carries, or None.

    Why: the server (PID 1) and pytest itself both run /app/.venv/bin/python, so
    /proc shows three processes whose comm is "python", and a peak read by comm
    alone would not be the peak of the child. The venv carries the very same
    interpreter under python3.13 and python3 as well, and one of those names
    belongs to the measured child alone. processes_peak == 1 of the sampler is
    the proof per run, so a name that turned out not to be unique fails the
    test instead of quietly mixing three processes into one peak.
    """
    folder = PurePosixPath(executable).parent
    own = PurePosixPath(executable).name
    for name in ALIAS_NAMES:
        if name == own:
            continue
        candidate = str(folder / name)
        if exists(candidate):
            return candidate
    return None


def comm_of_path(path: str) -> str:
    """The comm the kernel gives a process started from this path: the file name, cut at COMM_MAX."""
    return PurePosixPath(path).name[:COMM_MAX]


def trace_marks(text: str) -> list[str]:
    """The step words of the MARK lines of a detect trace, in order."""
    marks: list[str] = []
    for line in text.splitlines():
        if not line.startswith("MARK "):
            continue
        for part in line.split():
            if part.startswith("step="):
                marks.append(part.removeprefix("step="))
    return marks


def extract_ms(text: str) -> int | None:
    """The milliseconds of the last EXTRACT line of a detect trace, or None when there is none."""
    found = None
    for line in text.splitlines():
        if not line.startswith("EXTRACT ms="):
            continue
        rest = line.removeprefix("EXTRACT ms=").strip()
        if rest.isdigit():
            found = int(rest)
    return found


def work_word(end: str, marks: Sequence[str]) -> str:
    """One word for how the work ended: the step it raised in, done, or the end word of the child."""
    if marks and marks[-1].startswith("raised:"):
        return marks[-1]
    if end == "ok" and "done" in marks:
        return "done"
    return end


def projected_s(pages: int = PROJECTION_PAGES) -> tuple[int, int]:
    """The projected seconds for that many pages, from the 8 to 11 s per page of the research."""
    return (pages * PAGE_SECONDS[0], pages * PAGE_SECONDS[1])


def guard_answer(headroom: int | None, kind: str) -> bool:
    """What the RAM guard would have said for one further child of this kind: its need plus the reserve."""
    return memory_guard.admits(headroom, need=memory_guard.NEED[kind] + memory_guard.RESERVE)


# -- container helpers ----------------------------------------------------------------------------


def memory_current_bytes(root: Path = hardware.CGROUP_ROOT) -> int | None:
    """memory.current of this cgroup in bytes, or None when it cannot be read."""
    try:
        text = (root / "memory.current").read_text(encoding="ascii").strip()
    except OSError:
        return None
    return int(text) if text.isdigit() else None


async def _settle() -> tuple[int, int | None, bool]:
    """Wait until the cgroup gave the flood back; the milliseconds, the last memory.current, and whether it did.

    Runs after every sampling thread has ended, so pytest allocates as little
    as it can while the kernel still holds the memory of the dead child.
    """
    limit = hardware.memory_limit(hardware.CGROUP_ROOT)
    started = time.monotonic()
    current = memory_current_bytes()
    while not settled(current, limit) and time.monotonic() - started < SETTLE_DEADLINE_S:
        await asyncio.sleep(SETTLE_POLL_S)
        current = memory_current_bytes()
    return round((time.monotonic() - started) * 1000), current, settled(current, limit)


def oom_reading(pid: int | str) -> tuple[int | None, int | None]:
    """oom_score_adj and oom_score of one process out of /proc, None for each one that cannot be read."""
    values: list[int | None] = []
    for name in ("oom_score_adj", "oom_score"):
        try:
            values.append(oom_value((PROC / str(pid) / name).read_text(encoding="ascii", errors="replace")))
        except OSError:
            values.append(None)
    return values[0], values[1]


@dataclass(slots=True)
class OomWatch:
    """What the kernel says about the OOM rank of the child, of pytest and of the server, while the child runs.

    Read by the parent: in the jail the child cannot read its own /proc. adj
    is every oom_score_adj seen on a process with this comm, child_peak the
    highest oom_score among them, and self_* and server_* are the readings of
    pytest (/proc/self) and of the server (/proc/1) in the sample that saw
    that peak, so the three numbers come from the same moment.
    """

    comm: str
    interval_s: float = OOM_WATCH_S
    adj: set[int] = field(default_factory=set)
    child_peak: int | None = None
    readings: int = 0
    self_adj: int | None = None
    self_score: int | None = None
    server_adj: int | None = None
    server_score: int | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def __enter__(self) -> "OomWatch":
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(self.interval_s)

    def sample(self) -> None:
        own, server = oom_reading("self"), oom_reading(SERVER_PID)
        for pid in own_pids():
            if comm_of(PROC / str(pid)) != self.comm:
                continue
            adj, score = oom_reading(pid)
            if adj is None and score is None:
                continue
            self.readings += 1
            if adj is not None:
                self.adj.add(adj)
            if score is not None and (self.child_peak is None or score > self.child_peak):
                self.child_peak = score
                self.self_adj, self.self_score = own
                self.server_adj, self.server_score = server

    def adj_word(self) -> str:
        """The oom_score_adj values seen, sorted and joined, or DASH when none was read."""
        return ",".join(str(value) for value in sorted(self.adj)) or DASH


def _interpreter() -> str:
    """The interpreter the measured child is started from; a test without a unique name is no measurement."""
    alias = sampled_interpreter(sys.executable)
    if alias is None:
        pytest.fail(
            f"no second name of {sys.executable} in its folder ({', '.join(ALIAS_NAMES)}): "
            "/proc could not tell the child from the server and from pytest"
        )
    return alias


def _cgroup_limit_mib() -> int:
    """The memory limit of this cgroup in MiB; without one no flood runs here."""
    limit = hardware.memory_limit(hardware.CGROUP_ROOT)
    if limit is None:
        pytest.fail(
            "memory.max of this cgroup names no limit: a flood without a cgroup limit would call the OOM "
            "killer of the host and could end the server (PID 1) and the whole suite. Run these tests only "
            "in the memory capped container sbx-mem (sandbox.yml, -k memflood)."
        )
    return limit // MIB


def _declared_cap_mib() -> int:
    """The limit the workflow says it set, as a counter check against memory.max."""
    raw = os.environ.get(CAP_ENV, "")
    if not raw.isdigit() or int(raw) <= 0:
        pytest.fail(
            f"{CAP_ENV} names no limit: these tests belong in the memory capped container sbx-mem only "
            '(sandbox.yml runs them with -k memflood and excludes them elsewhere with -k "not memflood")'
        )
    return int(raw)


def _answer(out: Path) -> dict[str, Any] | None:
    """The last answer the probe wrote, or None when it never got to write one."""
    try:
        return json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


async def _end_of(
    args: list[str],
    work: Path,
    *,
    timeout_s: float,
    read: tuple[str, ...] = (),
    profile: str = PROFILE,
) -> dict[str, object]:
    """Run one child in a product jail (detect unless named) and say how it ended: word, exit code, signal, tail."""
    try:
        await child.run_child(
            args,
            profile=profile,
            cwd=work,
            read=read,
            write=(str(work),),
            timeout_s=timeout_s,
            diagnose=True,
        )
    except child.ChildFailed as failed:
        word = f"signal:{failed.signal}" if failed.signal is not None else f"exit:{failed.exit_code}"
        return {"end": word, "exit": failed.exit_code, "signal": failed.signal, "tail": failed.stderr_tail or DASH}
    except child.ChildTimeout:
        return {"end": "timeout", "exit": None, "signal": None, "tail": DASH}
    return {"end": "ok", "exit": 0, "signal": None, "tail": DASH}


def _flood_args(interpreter: str, target_mib: int, out: Path, *, cap_mib: int | None = None) -> list[str]:
    """The flood command, optionally behind the cap probe (the positive control of the apparatus)."""
    flood = [interpreter, "-I", str(FLOOD), str(target_mib), str(FLOOD_STEP_MIB), str(out), str(FLOOD_HOLD_S)]
    if cap_mib is None:
        return flood
    return [sys.executable, "-I", str(AS_CAP), str(cap_mib * MIB), *flood]


def _work_args(interpreter: str, models: Path, out: Path, *, cap_mib: int | None = None) -> list[str]:
    """The real detect work of profile_work.py, optionally behind the cap probe."""
    work = [interpreter, "-I", str(WORK_DRIVER), "detect", str(models), str(out), str(DETECT_DUMP_EVERY_S)]
    if cap_mib is None:
        return work
    return [sys.executable, "-I", str(AS_CAP), str(cap_mib * MIB), *work]


def _trace_text(out: Path) -> str:
    text = ""
    with contextlib.suppress(OSError):
        text = (out / TRACE_FILE).read_text(encoding="ascii", errors="replace")
    return text


def _models_or_skip() -> Path:
    models = Path(os.environ.get("PII_MODELS", "/models"))
    if not (models / "gliner2").is_dir():
        pytest.skip("no models for detect")
    return models


async def _beat() -> tuple[bool, int | None]:
    """Whether the server still answers over its socket, and in how many ms.

    A server the kernel has ended answers with a broken connection, not with a
    word. That is a measured "no", not a crash of the measurement: the flood
    test has to get as far as writing its line. The outside step of sandbox.yml
    is what really proves this case, because nothing inside the container can
    be written once its PID 1 is gone.
    """
    try:
        answer, ms = await asyncio.to_thread(_heartbeat)
    # Any failure of the call is a server that no longer answers.
    except Exception:
        return False, None
    return answer == HEARTBEAT, ms


async def _left_and_zombies(answer: Mapping[str, Any] | None) -> tuple[list[int], list[int]]:
    """What the group of the probe left behind, and the zombies of this uid."""
    pgid = answer.get("pgid") if answer else None
    left = await asyncio.to_thread(settled_group, int(pgid)) if isinstance(pgid, int) else []
    found = await asyncio.to_thread(settled_zombies)
    return left, found


def _subreaper(on: bool) -> None:
    """Make pytest the reaper of orphans in its tree, or stop that again."""
    import ctypes

    libc: Any = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_CHILD_SUBREAPER, int(on), 0, 0, 0) != 0:
        pytest.fail(f"prctl(PR_SET_CHILD_SUBREAPER, {int(on)}) failed with errno {ctypes.get_errno()}")


def _reap_orphan(pid: int | None) -> None:
    """Collect the flood child if the meter died before it could; it is ours as subreaper then."""
    if pid is None or sys.platform == "win32":
        return
    deadline = time.monotonic() + SETTLE_DEADLINE_S
    while time.monotonic() < deadline:
        try:
            done, _ = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            return
        if done:
            return
        time.sleep(SETTLE_POLL_S)


async def _flood_run(
    interpreter: str,
    target_mib: int,
    work: Path,
    *,
    cap_mib: int | None,
) -> dict[str, Any]:
    """One flood through the meter: the events and the headroom around it, its readings, the end, and what is left.

    pytest starts only probes/flood_meter.py and waits for it from outside; no
    thread of pytest reads /proc while the flood runs (owner 2026-12-15,
    variant B). The meter starts the product jail command built here with
    jail_argv and child_env and writes every sample to meter.json.
    """
    out = work / "flood.json"
    meter_out = work / "meter.json"
    spec = {
        "argv": jail.jail_argv(PROFILE, _flood_args(interpreter, target_mib, out, cap_mib=cap_mib), write=(str(work),)),
        "env": child.child_env(profile=PROFILE),
        "cwd": str(work),
        "comm": comm_of_path(interpreter),
        "pytest_pid": os.getpid(),
        "timeout_s": FLOOD_TIMEOUT_S,
        "interval_s": METER_SAMPLE_S,
    }
    (work / "meter-spec.json").write_text(json.dumps(spec), encoding="utf-8")
    before = memory_guard.memory_events()
    headroom_before = memory_guard.headroom_bytes()
    started = time.monotonic()
    _subreaper(True)
    try:
        with (work / "meter-self-stderr.txt").open("wb") as meter_stderr:
            meter = await asyncio.create_subprocess_exec(
                sys.executable,
                "-I",
                str(METER),
                str(work / "meter-spec.json"),
                str(meter_out),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=meter_stderr,
            )
            meter_code = await asyncio.wait_for(meter.wait(), timeout=FLOOD_TIMEOUT_S + SETTLE_DEADLINE_S)
        reading = _answer(meter_out) or {}
        await asyncio.to_thread(_reap_orphan, reading.get("child_pid"))
    finally:
        _subreaper(False)
    elapsed_ms = round((time.monotonic() - started) * 1000)
    settle_ms, settle_current, settle_ok = await _settle()
    after = memory_guard.memory_events()
    headroom_after = memory_guard.headroom_bytes()
    answer = _answer(out)
    heartbeat_ok, heartbeat_ms = await _beat()
    left, zombies = await _left_and_zombies(answer)
    meter_end = meter_word(meter_code, bool(reading.get("done")))
    adjs = reading.get("child_oom_score_adj") or []
    limits = reading.get("as_limit") or []
    return {
        "target_mib": target_mib,
        "cap_mib": cap_mib,
        # Without a done reading the meter died in the gap; the child had ended
        # before it, the kernel takes the 999 only when no 1000 is left alive.
        "end": reading.get("end") or WINDOW_KILL,
        "exit": reading.get("exit"),
        "signal": reading.get("signal"),
        "tail": reading.get("tail") or DASH,
        "meter_end": meter_end,
        "meter_exit": meter_code,
        "meter_raise_error": reading.get("meter_raise_error") or DASH,
        "meter_oom_score_adj": reading.get("meter_oom_score_adj"),
        "meter_oom_score": reading.get("meter_oom_score"),
        "total_mib": answer.get("total_mib") if answer else None,
        "steps": answer.get("steps") if answer else None,
        "probe_error": (answer.get("error") if answer else None) or DASH,
        "probe_done": answer.get("done") if answer else None,
        "vmhwm_kb": reading.get("vmhwm_kb"),
        "vmpeak_kb": reading.get("vmpeak_kb"),
        "as_limit": ",".join(str(value) for value in limits) or DASH,
        "samples": reading.get("samples", 0),
        "processes_peak": reading.get("processes_peak", 0),
        "oom_growth": event_growth(before, after, "oom"),
        "oom_kill_growth": event_growth(before, after, "oom_kill"),
        "events_before": before,
        "events_after": after,
        "headroom_before": headroom_before,
        "headroom_low": reading.get("headroom_low"),
        "headroom_high": reading.get("headroom_high"),
        "headroom_after": headroom_after,
        "headroom_samples": reading.get("headroom_samples", 0),
        "heartbeat_ok": heartbeat_ok,
        "heartbeat_ms": heartbeat_ms,
        "left": len(left),
        "zombies": len(zombies),
        "elapsed_ms": elapsed_ms,
        "settle_ms": settle_ms,
        "settle_current_bytes": settle_current,
        "settled": settle_ok,
        "child_oom_score_adj": ",".join(str(value) for value in adjs) or DASH,
        "child_oom_score_peak": reading.get("child_oom_score_peak"),
        "oom_readings": reading.get("oom_readings", 0),
        "self_oom_score_adj": reading.get("self_oom_score_adj"),
        "self_oom_score": reading.get("self_oom_score"),
        "server_oom_score_adj": reading.get("server_oom_score_adj"),
        "server_oom_score": reading.get("server_oom_score"),
    }


def _flood_fields(run: Mapping[str, Any]) -> dict[str, object]:
    """The tokens of one flood for the job log, without the two whole event mappings."""
    skip = {"events_before", "events_after", "tail"}
    return {name: value for name, value in run.items() if name not in skip}


# -- L-02-12: the cgroup limit, read before any flood ----------------------------------------------


def test_l_02_12_memflood_the_cgroup_limit_is_read_before_any_flood(capsys: pytest.CaptureFixture[str]) -> None:
    """The limit, the headroom and the event counters of the capped container, as numbers."""
    declared_mib = _declared_cap_mib()
    limit_mib = _cgroup_limit_mib()
    headroom = memory_guard.headroom_bytes()
    events = memory_guard.memory_events()
    facts: dict[str, Any] = {
        "declared_mib": declared_mib,
        "limit_mib": limit_mib,
        "headroom_bytes": headroom,
        "oom": (events or {}).get("oom"),
        "oom_kill": (events or {}).get("oom_kill"),
        "events": events,
        "cgroup": hardware.detect().cgroup,
    }
    line = measured("l_02_12_cgroup", {name: value for name, value in facts.items() if name != "events"})
    _say(capsys, line)
    record_measurement("l_02_12_cgroup", facts)

    # The workflow says what it set, the kernel says what it is: two spellings
    # of the same number, so a container started without the cap is never
    # measured as if it had one.
    assert limit_mib == declared_mib, line
    assert events is not None, f"{line}: no memory.events, so no oom_kill can be counted (cgroup v1?)"
    assert headroom is not None, line


# -- L-02-12: the flood in the product jail of detect ----------------------------------------------


async def test_l_02_12_memflood_a_flood_in_the_detect_jail_ends_at_the_oom_killer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One and a half times the cgroup limit in the detect jail (FLOOD_REPEATS, one): the kernel ends the child.

    Since plan 02-41 the jail sets oom_score_adj=1000. The flood must end with
    killed=child, and the oom_score the kernel computes for the child must lie
    above the one of pytest and of the server. No retry and no skip: a flood
    in which the kernel takes pytest ends this step red, and the outside step
    of sandbox.yml reads killed=other. That is the finding. The OOM records
    step of sandbox.yml judges the victims from the kernel's own table.
    """
    interpreter = _interpreter()
    target_mib = flood_target_mib(_cgroup_limit_mib())
    repeats: list[dict[str, Any]] = []
    for repeat in range(FLOOD_REPEATS):
        work = tmp_path / f"{JOBS['flood']}-{repeat}"
        work.mkdir()

        # Before the first allocation and flushed: the measuring step of
        # sandbox.yml tees its output into a file on the runner, so this line
        # outlives the container even if the kernel ends its server. A missing
        # line is a finding of its own (killed=before_flood of the outside step).
        _say(capsys, f"L-02-12 flood started repeat={repeat}")
        run = await _flood_run(interpreter, target_mib, work, cap_mib=None)
        run["repeat"] = repeat
        run["killed"] = killed_word(
            child_failed=run["end"] != "ok",
            oom_kill_growth=run["oom_kill_growth"],
            heartbeat_ok=bool(run["heartbeat_ok"]),
        )
        line = measured("l_02_12_oom_repeats", _flood_fields(run))
        _say(capsys, line)
        if repeat == 0:
            # The keys of plan 02-28 stay, from the first repeat, so the two plans compare.
            guard = {
                "need_bytes": {kind: memory_guard.NEED[kind] + memory_guard.RESERVE for kind in GUARD_KINDS},
                "detect_in_need": PROFILE in memory_guard.NEED,
                **{
                    f"{kind}_{when}": guard_answer(run[f"headroom_{when}"], kind)
                    for kind in GUARD_KINDS
                    for when in ("before", "low", "after")
                },
            }
            guard_line = measured(
                "l_02_12_guard", {name: value for name, value in guard.items() if name != "need_bytes"}
            )
            _say(capsys, measured("l_02_12_flood", _flood_fields(run)), guard_line)
            record_measurement("l_02_12_flood", run)
            record_measurement("l_02_12_guard", guard)
        repeats.append(run)
        # After every repeat, so a red one still leaves the ones before it on disk.
        record_measurement("l_02_12_oom_repeats", repeats)

        assert run["meter_end"] in {SURVIVED, WINDOW_KILL}, f"{line}: the meter ended in no named way"
        assert run["meter_oom_score_adj"] == METER_OOM_SCORE_ADJ, f"{line}: the meter did not run at 999"
        if run["meter_end"] == WINDOW_KILL:
            # The named end of variant B: the child first, then the meter in the gap.
            assert (run["oom_kill_growth"] or 0) >= 2, f"{line}: the meter died without a kill of the child before it"
        assert run["samples"] >= 1, f"{line}: /proc never showed the child, so no peak of it was read"
        assert run["processes_peak"] == 1, f"{line}: the sampled comm matched more than the measured child"
        assert run["settled"], f"{line}: memory.current stayed at or above half the limit for {SETTLE_DEADLINE_S} s"
        assert (run["oom_kill_growth"] or 0) >= 1, f"{line}: the flood never reached the OOM killer of the cgroup"
        assert run["killed"] == CHILD, f"{line}: the kernel did not end the child"
        assert run["heartbeat_ok"], f"{line}: the server of the capped container no longer answers"
        assert run["child_oom_score_adj"] == str(CHILD_OOM_SCORE_ADJ), f"{line}: the child did not run at 1000"
        # The counter check in the numbers of the kernel, not in the value the jail wrote.
        peak = run["child_oom_score_peak"]
        assert peak is not None, f"{line}: no oom_score of the child was read"
        assert run["self_oom_score"] is not None, f"{line}: no oom_score of pytest was read"
        assert run["server_oom_score"] is not None, f"{line}: no oom_score of the server was read"
        assert peak > run["self_oom_score"], f"{line}: the kernel ranks pytest at or above the child"
        assert peak > run["server_oom_score"], f"{line}: the kernel ranks the server at or above the child"
        meter_score = run["meter_oom_score"]
        assert meter_score is not None, f"{line}: no oom_score of the meter was read"
        assert peak > meter_score > run["self_oom_score"], f"{line}: the ladder child > meter > pytest does not hold"
        assert run["left"] == 0, line
        assert run["zombies"] == 0, line

    _say(capsys, f"L-02-12 killed=child repeats={len(repeats)}/{FLOOD_REPEATS}")


async def test_l_02_12_memflood_the_same_flood_under_a_small_cap_never_reaches_the_oom_killer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Positive control: with 256 MiB of address space in front, the allocation is refused and oom_kill stays put.

    Without it the growth of oom_kill in the flood above would prove nothing:
    it could come from the measuring setup instead of from the flood. The
    apparatus has to tell a refused allocation from a kill by the kernel.
    """
    interpreter = _interpreter()
    target_mib = flood_target_mib(_cgroup_limit_mib())
    work = tmp_path / str(JOBS["flood_capped"])
    work.mkdir()

    run = await _flood_run(interpreter, target_mib, work, cap_mib=CAPPED_CAP_MIB)
    line = measured("l_02_12_flood_capped", _flood_fields(run))
    _say(capsys, line)
    record_measurement("l_02_12_flood_capped", run)

    refused = run["probe_error"] == "MemoryError" or run["end"] != "ok"
    assert refused, f"{line}: neither the probe nor the child reported a refused allocation"
    assert run["oom_kill_growth"] == 0, f"{line}: a capped run must never reach the OOM killer"
    assert run["left"] == 0, line
    assert run["zombies"] == 0, line


# -- L-02-12: oom_score_adj in the jail of every profile (plan 02-41) -------------------------------


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_l_02_12_every_jailed_child_runs_at_oom_score_adj_1000(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The probe in the jail of this profile: the parent reads exactly 1000, and the child cannot write 0."""
    interpreter = _interpreter()
    work = tmp_path / str(JOBS["oom_adj"] + sorted(PROFILES).index(profile))
    work.mkdir()
    out = work / "oom_adj.json"
    args = [interpreter, "-I", str(OOM_ADJ_PROBE), str(out), str(OOM_HOLD_S), str(SERVER_OOM_SCORE_ADJ)]
    with OomWatch(comm=comm_of_path(interpreter)) as oom:
        end = await _end_of(args, work, timeout_s=OOM_TIMEOUT_S, profile=profile)
    answer = _answer(out) or {}
    facts: dict[str, Any] = {
        "profile": profile,
        "end": end["end"],
        "oom_score_adj": oom.adj_word(),
        "oom_score_peak": oom.child_peak,
        "readings": oom.readings,
        "lower_error": answer.get("lower_error") or DASH,
        "server_oom_score_adj": oom.server_adj,
    }
    line = measured(f"l_02_12_oom_adj_{profile}", facts)
    _say(capsys, line)
    record_measurement(f"l_02_12_oom_adj_{profile}", facts)

    assert end["end"] == "ok", f"{line}: the probe did not end cleanly ({end['tail']})"
    assert oom.readings >= 1, f"{line}: /proc never showed the child"
    assert oom.adj == {CHILD_OOM_SCORE_ADJ}, f"{line}: the child did not run at exactly 1000"
    assert answer.get("lower_error") not in {None, DASH}, f"{line}: the child put itself back to 0"


async def _unjailed_probe(interpreter: str, out: Path, lower_to: int) -> dict[str, Any]:
    """The probe outside the jail: raise to UNJAILED_RAISE_TO, lower to lower_to; the parent reads the value it kept."""
    process = await asyncio.create_subprocess_exec(
        interpreter,
        "-I",
        str(OOM_ADJ_PROBE),
        str(out),
        str(OOM_HOLD_S),
        str(lower_to),
        str(UNJAILED_RAISE_TO),
    )
    kept: int | None = None
    deadline = time.monotonic() + OOM_TIMEOUT_S
    answer = None
    while answer is None and time.monotonic() < deadline and process.returncode is None:
        answer = _answer(out)
        if answer is None:
            await asyncio.sleep(OOM_WATCH_S)
    if answer is not None:
        # The probe holds OOM_HOLD_S after its answer: the value it kept is still in /proc.
        kept = oom_reading(int(answer["pid"]))[0]
    code = await asyncio.wait_for(process.wait(), timeout=OOM_TIMEOUT_S)
    answer = answer or {}
    return {
        "lower_to": lower_to,
        "exit": code,
        "raise_error": answer.get("raise_error") or DASH,
        "lower_error": answer.get("lower_error") or DASH,
        "kept": kept,
    }


async def test_l_02_12_lowering_oom_score_adj_outside_the_jail_stops_at_the_minimum(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The kernel rule without Landlock (owner 2026-12-15, variant A): 500 then 0 goes through, 500 then -1 does not.

    A counter check with a pattern other than the product: no jail, no
    Landlock, only the kernel. It shows that the jail, not the kernel, keeps a
    child at 1000: the kernel alone lets an unprivileged process go back down
    to oom_score_adj_min (the value a CAP_SYS_RESOURCE process set last, 0 in
    the container), never below it.
    """
    interpreter = _interpreter()
    work = tmp_path / "oom-unjailed"
    work.mkdir()
    own_adj, _ = oom_reading("self")
    to_server = await _unjailed_probe(interpreter, work / "to-server.json", SERVER_OOM_SCORE_ADJ)
    below = await _unjailed_probe(interpreter, work / "below-min.json", UNJAILED_BELOW_MIN)
    facts: dict[str, Any] = {
        "pytest_oom_score_adj": own_adj,
        "raise_to": UNJAILED_RAISE_TO,
        "to_server": to_server,
        "below_min": below,
    }
    line = measured(
        "l_02_12_oom_adj_unjailed",
        {
            "pytest_oom_score_adj": own_adj,
            "raise_to": UNJAILED_RAISE_TO,
            **{f"to_server_{name}": value for name, value in to_server.items()},
            **{f"below_min_{name}": value for name, value in below.items()},
        },
    )
    _say(capsys, line)
    record_measurement("l_02_12_oom_adj_unjailed", facts)

    # The minimum this rule is measured against: pytest runs at 0, like the server.
    assert own_adj == SERVER_OOM_SCORE_ADJ, line
    for run in (to_server, below):
        assert run["exit"] == 0, line
        assert run["raise_error"] == DASH, f"{line}: raising needs no right"
    assert to_server["lower_error"] == DASH, f"{line}: lowering to the minimum should go through"
    assert to_server["kept"] == SERVER_OOM_SCORE_ADJ, line
    assert below["lower_error"] == REFUSED_EACCES, f"{line}: lowering below the minimum needs CAP_SYS_RESOURCE"
    assert below["kept"] == UNJAILED_RAISE_TO, line


# -- L-02-12: the address space of the real detect work, and the cap ladder -------------------------


async def test_l_02_12_the_detect_work_peaks_and_the_cap_ladder_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """VmPeak of the real detect work in its jail, three caps over it, the proposal and the wall clock numbers."""
    models = _models_or_skip()
    interpreter = _interpreter()
    comm = comm_of_path(interpreter)
    work = tmp_path / str(JOBS["vmpeak"])
    work.mkdir()

    started = time.monotonic()
    with PeakSampler(comm=comm) as sampler:
        end = await _end_of(
            _work_args(interpreter, models, work),
            work,
            timeout_s=DETECT_TIMEOUT_S,
            read=(str(models),),
        )
    elapsed_ms = round((time.monotonic() - started) * 1000)
    text = _trace_text(work)
    marks = trace_marks(text)
    word = work_word(str(end["end"]), marks)
    vmpeak_kb = sampler.vmpeak_kb
    as_limit = ",".join(sorted(sampler.as_limits)) or DASH
    plain: dict[str, Any] = {
        "end": end["end"],
        "word": word,
        "ms": elapsed_ms,
        "extract_ms": extract_ms(text),
        "vmpeak_kb": vmpeak_kb,
        "vmhwm_kb": sampler.vmhwm_kb,
        "as_limit": as_limit,
        "samples": sampler.samples,
        "processes_peak": sampler.processes_peak,
        "marks": ",".join(marks) or DASH,
    }
    line = measured("l_02_12_detect_vmpeak", plain)
    _say(capsys, line)
    record_measurement("l_02_12_detect_vmpeak", plain)

    assert sampler.samples >= 1, f"{line}: /proc never showed the detect child"
    assert sampler.processes_peak == 1, f"{line}: the sampled comm matched more than the measured child"
    # The product gate of the cap (owner 2026-12-14): the detect work runs under
    # the cap of its profile and still reaches done.
    assert word == "done", f"{line}: the detect work of the dummy has to run through under the cap of its profile"
    # Both spellings have to agree, the profile and what /proc of the real child
    # shows, so a measurement never calls an uncapped run a capped one.
    product_cap = DETECT.address_space
    assert product_cap is not None, f"{line}: the profile of detect lost its address space cap"
    assert as_limit == str(product_cap), f"{line}: /proc of the child does not show the cap of the profile"

    # The rung at the VmPeak itself, without a gate (plan 02-41): where detect
    # really fails, or that it still runs through. Its only assertion is that
    # it ran; its word is the measurement.
    boundary_mib = boundary_cap_mib(vmpeak_kb)
    assert rung_runs(boundary_mib, product_cap), f"{line}: the VmPeak lies above the cap of the profile"
    boundary_work = tmp_path / f"{JOBS['ladder']}-{boundary_mib}-boundary"
    boundary_work.mkdir()
    boundary_started = time.monotonic()
    with PeakSampler(comm=comm) as boundary_sampler:
        boundary_end = await _end_of(
            _work_args(interpreter, models, boundary_work, cap_mib=boundary_mib),
            boundary_work,
            timeout_s=DETECT_TIMEOUT_S,
            read=(str(models),),
        )
    boundary_text = _trace_text(boundary_work)
    boundary_marks = trace_marks(boundary_text)
    rungs: list[dict[str, Any]] = [
        {
            "factor": BOUNDARY_FACTOR,
            "gated": False,
            "cap_mib": boundary_mib,
            "vmpeak_ref_kb": vmpeak_kb,
            "slack_kb": boundary_mib * KIB - vmpeak_kb,
            "end": boundary_end["end"],
            "exit": boundary_end["exit"],
            "signal": boundary_end["signal"],
            "word": work_word(str(boundary_end["end"]), boundary_marks),
            "last_mark": boundary_marks[-1] if boundary_marks else DASH,
            "ms": round((time.monotonic() - boundary_started) * 1000),
            "extract_ms": extract_ms(boundary_text),
            "vmhwm_kb": boundary_sampler.vmhwm_kb,
            "vmpeak_kb": boundary_sampler.vmpeak_kb,
            "as_limit": ",".join(sorted(boundary_sampler.as_limits)) or DASH,
            "samples": boundary_sampler.samples,
            "reached_done": "done" in boundary_marks,
            "marks": ",".join(boundary_marks) or DASH,
            "tail": boundary_end["tail"],
        }
    ]
    for factor, cap_mib in zip(LADDER_FACTORS, ladder_caps_mib(vmpeak_kb), strict=True):
        if not rung_runs(cap_mib, product_cap):
            rungs.append(
                {
                    "factor": factor,
                    "gated": factor == GATED_FACTOR,
                    "cap_mib": cap_mib,
                    "word": OVER_PRODUCT_CAP,
                    "reached_done": None,
                    "tail": DASH,
                }
            )
            continue
        rung_work = tmp_path / f"{JOBS['ladder']}-{cap_mib}"
        rung_work.mkdir()
        rung_started = time.monotonic()
        with PeakSampler(comm=comm) as rung_sampler:
            rung_end = await _end_of(
                _work_args(interpreter, models, rung_work, cap_mib=cap_mib),
                rung_work,
                timeout_s=DETECT_TIMEOUT_S,
                read=(str(models),),
            )
        rung_text = _trace_text(rung_work)
        rung_marks = trace_marks(rung_text)
        rungs.append(
            {
                "factor": factor,
                "gated": factor == GATED_FACTOR,
                "cap_mib": cap_mib,
                "end": rung_end["end"],
                "exit": rung_end["exit"],
                "signal": rung_end["signal"],
                "word": work_word(str(rung_end["end"]), rung_marks),
                "ms": round((time.monotonic() - rung_started) * 1000),
                "extract_ms": extract_ms(rung_text),
                "vmhwm_kb": rung_sampler.vmhwm_kb,
                "vmpeak_kb": rung_sampler.vmpeak_kb,
                "as_limit": ",".join(sorted(rung_sampler.as_limits)) or DASH,
                "samples": rung_sampler.samples,
                "reached_done": "done" in rung_marks,
                "marks": ",".join(rung_marks) or DASH,
                "tail": rung_end["tail"],
            }
        )

    ladder_lines = [measured("l_02_12_as_ladder", {k: v for k, v in rung.items() if k != "tail"}) for rung in rungs]
    peaks = {hardware.detect().architecture: vmpeak_kb}
    proposal: dict[str, Any] = {
        "vmpeak_kb": peaks,
        "factor": PROPOSAL_FACTOR,
        "grid_mib": GRID_MIB,
        "proposal_mib": proposal_mib(peaks),
        # Only computed here; the owner set 9728 MiB in profiles.py (2026-12-14).
        "set_here": False,
        "profile_mib": product_cap // MIB,
    }
    low_s, high_s = projected_s()
    wall_s_now = int(DETECT.wall_s)
    walltime: dict[str, Any] = {
        "dummy_ms": elapsed_ms,
        "extract_ms": extract_ms(text),
        "wall_s_now": wall_s_now,
        "projection_pages": PROJECTION_PAGES,
        "projection_s_per_page": f"{PAGE_SECONDS[0]}-{PAGE_SECONDS[1]}",
        "projection_s": f"{low_s}-{high_s}",
        "projection_over_wall": high_s > wall_s_now,
        "is_projection": True,
    }
    proposal_line = measured("l_02_12_proposal", {k: v for k, v in proposal.items() if k != "vmpeak_kb"})
    walltime_line = measured("l_02_12_walltime", walltime)
    _say(capsys, *ladder_lines, proposal_line, walltime_line)
    record_measurement("l_02_12_as_ladder", rungs)
    record_measurement("l_02_12_proposal", proposal)
    record_measurement("l_02_12_walltime", walltime)

    gated = [rung for rung in rungs if rung["factor"] == GATED_FACTOR]
    report = "\n".join(ladder_lines)
    boundary = rungs[0]
    assert boundary["factor"] == BOUNDARY_FACTOR, report
    assert boundary["word"] != OVER_PRODUCT_CAP, report
    assert boundary["samples"] >= 1, f"{report}\n/proc never showed the child of the rung at the VmPeak"
    assert len(gated) == 1, report
    # Over the cap of the profile the rung cannot run; the gate is then the
    # detect run above, which reached done under the lower cap of the profile.
    assert gated[0]["word"] in {"done", OVER_PRODUCT_CAP}, (
        f"{report}\nan address space cap of twice the VmPeak already breaks torch"
    )
