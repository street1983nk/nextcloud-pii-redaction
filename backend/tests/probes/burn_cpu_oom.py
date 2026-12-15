"""Test-only probe for plan 02-38 (L-02-17, AR-02-17): more than one core, then an end like an OOM kill.

    python -I burn_cpu_oom.py <out.json> <workers> <target_cpu_s> <end>

<end> is "sigkill" or "exit". The probe takes the place of the soffice call in
the jail of the "soffice" profile (the runner stays real). It first writes its
process group into <out.json>, then forks up to <workers> children that burn
CPU in short slices and end; it reaps them and keeps the RUSAGE_CHILDREN delta
of its own run. It stops forking once the delta reaches <target_cpu_s> or its
own wall budget (WALL_BUDGET_S, below the 120 s of the profile) runs out,
reaps every child, writes the answer and ends:

    sigkill  it sends SIGKILL to itself (to no other process: every child is reaped by then)
    exit     it returns 1, the comparison without a signal

The answer (written as <out.json>.tmp and renamed, so a half answer is never read):

    pgid            its process group, written before the first fork as {"pgid": n, "phase": "started"}
    phase           "started", then "done"
    workers         the children kept running at once (the asked count, capped)
    workers_asked   the count of the call
    cores           the cores this process may run on
    target_cpu_s    the target of the call
    cpu_s           the RUSAGE_CHILDREN delta over the run, rounded to 0.1 s
    elapsed_s       the wall time of the run, rounded to 0.1 s
    children        how many children were forked in total
    target_reached  cpu_s >= target_cpu_s
    end             the end of the call

Why forked children and not threads: in one Python process the GIL lets one
thread compute at a time, so threads would keep one core busy. The CPU time of
forked children falls into the RUSAGE_CHILDREN delta of the run once they are
reaped, exactly like oosplash and the shell around a real soffice.

Why a SIGKILL to itself stands in for the OOM kill: inside the container there
is no memory cgroup of its own for one child, and RLIMIT_AS makes LibreOffice
end with bad_alloc and exit 134, not with signal 9 (run 46288391893). To the
parent a self SIGKILL looks the same as one from the OOM killer: signal 9 and
no last word. What the probe does not show: it proves which reason the runner
gives this corner, not that LibreOffice ever reaches the corner in operation.

Exit 2 on wrong arguments, without writing anything. Standard library only, no
import of the package: the probe stands for a converter that knows nothing of the app.
"""

import json
import os
import signal
import sys
import time

ENDS = ("sigkill", "exit")
# Never more children at once than this, so the probe cannot crowd out the run it is measured in.
MAX_WORKERS = 4
# Above the 125 CPU seconds of the soffice profile: a larger target is a wrong call, not a measurement.
MAX_TARGET_CPU_S = 200.0
# Below the 120 s wall clock of the soffice profile, so the runner sees the end of the probe and not its own timeout.
WALL_BUDGET_S = 100.0
# CPU seconds one child burns before it ends; short, so the parent stops close to the target.
SLICE_CPU_S = 0.5
EXIT_COMPARISON = 1


def parse(argv: list[str]) -> tuple[str, int, float, str] | None:
    """out, workers, target_cpu_s and end, or None for anything wrong or implausible."""
    if len(argv) != 4:
        return None
    out, workers, target, end = argv
    if not out or not workers.isascii() or not workers.isdigit() or end not in ENDS:
        return None
    try:
        target_cpu_s = float(target)
    except ValueError:
        return None
    if int(workers) < 1 or not 0 < target_cpu_s <= MAX_TARGET_CPU_S:
        return None
    return out, int(workers), target_cpu_s, end


def cores() -> int:
    """The cores this process may run on (affinity where the platform has it)."""
    affinity = getattr(os, "sched_getaffinity", None)
    if affinity is not None:
        return max(1, len(affinity(0)))
    return max(1, os.cpu_count() or 1)


def capped_workers(asked: int, available: int) -> int:
    """At most the cores and at most MAX_WORKERS, at least one."""
    return max(1, min(asked, available, MAX_WORKERS))


def _write(out: str, answer: dict[str, object]) -> None:
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle, sort_keys=True)
    os.replace(temporary, out)


def _children_cpu_s() -> float:
    if sys.platform == "win32":
        return 0.0
    import resource

    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def _burn() -> None:
    """The body of one child: SLICE_CPU_S of CPU, then a plain end without cleanup."""
    stop = time.process_time() + SLICE_CPU_S
    value = 0
    while time.process_time() < stop:
        value = (value * 31 + 7) % 1_000_003
    os._exit(0)


def _fork() -> int:
    if sys.platform == "win32":
        msg = "fork needs a POSIX system"
        raise OSError(msg)
    pid = os.fork()
    if pid == 0:  # pragma: no cover - the child never returns
        _burn()
    return pid


def burn(workers: int, target_cpu_s: float) -> tuple[float, int, float]:
    """Keep workers children busy until the delta reaches the target or the budget ends; reap all of them.

    Gives the RUSAGE_CHILDREN delta, the number of children forked and the wall time.
    """
    if sys.platform == "win32":
        msg = "fork and wait need a POSIX system"
        raise OSError(msg)
    started = time.monotonic()
    before = _children_cpu_s()
    live: set[int] = set()
    forked = 0
    while True:
        spent = _children_cpu_s() - before
        if spent >= target_cpu_s or time.monotonic() - started >= WALL_BUDGET_S:
            break
        while len(live) < workers:
            live.add(_fork())
            forked += 1
        pid, _status = os.wait()
        live.discard(pid)
    while live:
        pid, _status = os.wait()
        live.discard(pid)
    return _children_cpu_s() - before, forked, time.monotonic() - started


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or sys.platform == "win32":
        return 2
    out, asked, target_cpu_s, end = parsed
    available = cores()
    workers = capped_workers(asked, available)
    pgid = os.getpgid(0)
    _write(out, {"pgid": pgid, "phase": "started"})
    cpu_s, forked, elapsed_s = burn(workers, target_cpu_s)
    _write(
        out,
        {
            "pgid": pgid,
            "phase": "done",
            "workers": workers,
            "workers_asked": asked,
            "cores": available,
            "target_cpu_s": target_cpu_s,
            "cpu_s": round(cpu_s, 1),
            "elapsed_s": round(elapsed_s, 1),
            "children": forked,
            "target_reached": cpu_s >= target_cpu_s,
            "end": end,
        },
    )
    if end == "sigkill":
        sys.stdout.flush()
        os.kill(os.getpid(), signal.SIGKILL)
    return EXIT_COMPARISON


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
