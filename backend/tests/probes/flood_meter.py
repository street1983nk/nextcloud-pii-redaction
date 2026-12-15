"""Test-only measuring process for the memory flood of L-02-12 (plan 02-41, owner 2026-12-15, variant B).

    python -I flood_meter.py <spec.json> <out.json>

Standard library only, never part of the product. Owner 2026-12-15,
"Variante B: Messprozess 999". Runs 49474961060 and 49495181863 showed a gap
right after the death of the flood child: the memory of the child is not
given back yet, the next allocation of another process of the cgroup invokes
the OOM killer, no task with oom_score_adj 1000 is left, and the kernel took
pytest (88 MB, adj 0). Waiting cannot close that gap, it lies before the first
statement pytest could run. So pytest no longer starts the flood itself and
reads nothing while it runs. This process does, and it is the next victim in
line:

    child (the jail raises it to 1000) > this meter (999) > pytest and server (0)

What it does, in this order:

1. writes 999 to /proc/self/oom_score_adj (raising needs no right) and reads
   it back; the child inherits 999 and the jail raises it to 1000;
2. starts the jail command of the spec (built by pytest with the product
   functions jail_argv and child_env) in a session of its own, stdin and
   stdout to /dev/null, stderr to a file in the work folder;
3. samples every interval_s, as the parent: /proc of every process of this
   uid whose comm is the comm of the spec (VmPeak, VmHWM, Max address space,
   oom_score_adj, oom_score), oom_score_adj and oom_score of pytest, of the
   server (PID 1) and of itself in the sample with the highest oom_score of
   the child, and the headroom of the cgroup as memory.max minus anon of
   memory.stat (the formula of memory_guard without its MemAvailable cap);
4. writes every sample as <out.json>.tmp and renames it, so a kill of this
   process in the gap leaves the last complete reading on disk;
5. when the child has ended (or at timeout_s, then with a kill of its group)
   it sends SIGKILL to the group of the child as reap_group does, writes the
   end word (ok, exit:<n>, signal:<n>, timeout) and done=true, and exits 0.

Exit 2 for a wrong argument list, an unreadable spec or off Linux.
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

PROC = Path("/proc")
CGROUP = Path("/sys/fs/cgroup")
METER_ADJ = 999
TAIL_BYTES = 400
SPEC_KEYS = ("argv", "env", "cwd", "comm", "pytest_pid", "timeout_s", "interval_s")


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="ascii", errors="replace")
    except OSError:
        return None


def _number(text: str | None) -> int | None:
    if text is None:
        return None
    stripped = text.strip()
    digits = stripped.removeprefix("-")
    return int(stripped) if digits.isdigit() and digits.isascii() else None


def oom_pair(pid: int | str) -> tuple[int | None, int | None]:
    """oom_score_adj and oom_score of one process, None for each that cannot be read."""
    folder = PROC / str(pid)
    return _number(_read(folder / "oom_score_adj")), _number(_read(folder / "oom_score"))


def status_values(text: str) -> dict[str, int]:
    """VmPeak and VmHWM in KiB out of /proc/<pid>/status."""
    found: dict[str, int] = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        fields = rest.split()
        if key in {"VmPeak", "VmHWM"} and fields and fields[0].isdigit():
            found[key] = int(fields[0])
    return found


def address_space(text: str) -> str:
    """The soft Max address space of /proc/<pid>/limits, or - when absent."""
    for line in text.splitlines():
        if line.startswith("Max address space"):
            fields = line.removeprefix("Max address space").split()
            if fields:
                return fields[0]
    return "-"


def headroom(root: Path = CGROUP) -> int | None:
    """memory.max minus anon of memory.stat, None without a limit or a reading."""
    limit = _number(_read(root / "memory.max"))
    stat = _read(root / "memory.stat")
    if limit is None or stat is None:
        return None
    for line in stat.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[0] == "anon" and fields[1].isdigit():
            return limit - int(fields[1])
    return None


def parse(argv: list[str]) -> tuple[dict[str, object], str] | None:
    """The spec and the answer path, or None for anything else."""
    if len(argv) != 2 or not argv[1].startswith("/"):
        return None
    try:
        spec = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(spec, dict) or any(key not in spec for key in SPEC_KEYS):
        return None
    return spec, argv[1]


def _write(out: str, answer: dict[str, object]) -> None:
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)


def _raise_self(value: int) -> str:
    try:
        fd = os.open("/proc/self/oom_score_adj", os.O_WRONLY)
        try:
            os.write(fd, str(value).encode("ascii"))
        finally:
            os.close(fd)
    except OSError as error:
        return f"{type(error).__name__}:{error.errno}"
    return "-"


class Meter:
    """The readings of one flood, kept as the answer that is written after every sample."""

    def __init__(self, spec: dict[str, object]) -> None:
        self.comm = str(spec["comm"])
        self.pytest_pid = int(str(spec["pytest_pid"]))
        self.uid = os.getuid() if sys.platform != "win32" else -1
        self.answer: dict[str, object] = {
            "meter_pid": os.getpid(),
            "meter_raise_error": "-",
            "meter_oom_score_adj": None,
            "child_pid": None,
            "samples": 0,
            "processes_peak": 0,
            "vmpeak_kb": 0,
            "vmhwm_kb": 0,
            "as_limit": [],
            "child_oom_score_adj": [],
            "child_oom_score_peak": None,
            "oom_readings": 0,
            "self_oom_score_adj": None,
            "self_oom_score": None,
            "server_oom_score_adj": None,
            "server_oom_score": None,
            "meter_oom_score": None,
            "headroom_low": None,
            "headroom_high": None,
            "headroom_samples": 0,
            "end": None,
            "exit": None,
            "signal": None,
            "tail": "-",
            "elapsed_ms": None,
            "done": False,
        }

    def _matching(self) -> list[int]:
        found = []
        for entry in PROC.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                if entry.stat().st_uid != self.uid:
                    continue
            except OSError:
                continue
            if (_read(entry / "comm") or "").strip() == self.comm:
                found.append(int(entry.name))
        return found

    def sample(self) -> None:
        answer = self.answer
        pids = self._matching()
        answer["processes_peak"] = max(int(str(answer["processes_peak"])), len(pids))
        for pid in pids:
            folder = PROC / str(pid)
            status = _read(folder / "status")
            if status is None:
                continue
            answer["samples"] = int(str(answer["samples"])) + 1
            values = status_values(status)
            answer["vmpeak_kb"] = max(int(str(answer["vmpeak_kb"])), values.get("VmPeak", 0))
            answer["vmhwm_kb"] = max(int(str(answer["vmhwm_kb"])), values.get("VmHWM", 0))
            limits = _read(folder / "limits")
            if limits is not None:
                seen = set(answer["as_limit"]) if isinstance(answer["as_limit"], list) else set()
                seen.add(address_space(limits))
                answer["as_limit"] = sorted(seen)
            adj, score = oom_pair(pid)
            if adj is None and score is None:
                continue
            answer["oom_readings"] = int(str(answer["oom_readings"])) + 1
            if adj is not None:
                kept = answer["child_oom_score_adj"]
                adjs = set(kept) if isinstance(kept, list) else set()
                adjs.add(adj)
                answer["child_oom_score_adj"] = sorted(adjs)
            peak = answer["child_oom_score_peak"]
            if score is not None and (peak is None or score > int(str(peak))):
                answer["child_oom_score_peak"] = score
                answer["self_oom_score_adj"], answer["self_oom_score"] = oom_pair(self.pytest_pid)
                answer["server_oom_score_adj"], answer["server_oom_score"] = oom_pair(1)
                answer["meter_oom_score"] = oom_pair("self")[1]
        room = headroom()
        if room is not None:
            answer["headroom_samples"] = int(str(answer["headroom_samples"])) + 1
            low, high = answer["headroom_low"], answer["headroom_high"]
            answer["headroom_low"] = room if low is None else min(int(str(low)), room)
            answer["headroom_high"] = room if high is None else max(int(str(high)), room)


def _kill_group(pid: int) -> None:
    """SIGKILL to the whole group the child led, as reap_group does; it may be gone."""
    if sys.platform == "win32":
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signal.SIGKILL)


def _end_word(code: int | None, timed_out: bool) -> tuple[str, int | None, int | None]:
    if timed_out:
        return "timeout", None, None
    if code is None:
        return "unknown", None, None
    if code < 0:
        return f"signal:{-code}", code, -code
    if code > 0:
        return f"exit:{code}", code, None
    return "ok", 0, None


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or not sys.platform.startswith("linux"):
        return 2
    spec, out = parsed
    meter = Meter(spec)
    meter.answer["meter_raise_error"] = _raise_self(METER_ADJ)
    meter.answer["meter_oom_score_adj"] = oom_pair("self")[0]
    _write(out, meter.answer)
    cwd = Path(str(spec["cwd"]))
    env = {str(key): str(value) for key, value in dict(spec["env"]).items()}  # type: ignore[arg-type]
    args = [str(part) for part in list(spec["argv"])]  # type: ignore[arg-type]
    interval = float(str(spec["interval_s"]))
    timeout = float(str(spec["timeout_s"]))
    started = time.monotonic()
    with open(cwd / "meter-stderr.txt", "wb") as stderr:
        child = subprocess.Popen(  # noqa: S603 - the product jail command pytest built for this test
            args,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=stderr,
            start_new_session=True,
        )
    meter.answer["child_pid"] = child.pid
    timed_out = False
    while child.poll() is None:
        meter.sample()
        _write(out, meter.answer)
        if time.monotonic() - started > timeout:
            timed_out = True
            _kill_group(child.pid)
            child.wait()
            break
        time.sleep(interval)
    _kill_group(child.pid)
    end, code, number = _end_word(child.returncode, timed_out)
    tail = (_read(cwd / "meter-stderr.txt") or "").strip()[-TAIL_BYTES:]
    meter.answer.update(
        {
            "end": end,
            "exit": code,
            "signal": number,
            "tail": tail or "-",
            "elapsed_ms": round((time.monotonic() - started) * 1000),
            "done": True,
        }
    )
    _write(out, meter.answer)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
