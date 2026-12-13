"""The /proc peak sampler of the container measurements (specified in plan 02-34, used by plan 02-35).

Why a sampler at all: ru_maxrss of RUSAGE_CHILDREN is the maximum over every
child that has already ended, and the container suite runs soffice children of
well over a gibibyte before the small ones, so a difference around one run is
practically zero and decides nothing (plan checker 11.12.2026). The peak of a
single child is only visible in /proc/<pid>/status of that child while it runs,
so it has to be read while it runs.

What one sample reads of every process of this uid whose comm matches:

    /proc/<pid>/status      VmPeak, VmHWM, Threads
    /proc/<pid>/task/*/stat the state letter of every thread (R counts)
    /proc/<pid>/limits      the soft "Max address space" of the process
    /proc/<pid>/fd          the entries that point at a socket:[...] node

socket_fds_peak alone proves nothing: a process whose /proc/<pid>/fd cannot be
read answers zero, and so does a measurement with two samples. fd_readable and
samples stand next to it for exactly that reason, and a connect() that begins
and ends between two samples stays invisible either way. The sampler never
names a syscall; it counts descriptors.

Linux only. Everywhere else own_pids() finds nothing, so every peak stays 0 and
samples stays 0: a sampler that finds nothing, never one that fakes a value.

This file depends on no test module on purpose (plan 02-34): the container
measurements import it from three different modules, and a helper that lives in
one of them would tie them together.
"""

import os
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

PROC: Final = Path("/proc")
# 5 ms. The shortest run that a gate of phase 2 reads out of this sampler is
# the Tesseract page of plan 02-35, which is built to take at least half a
# second; 5 ms leaves room for the twenty samples that gate asks for even if
# the process is only visible for a fraction of its run. One sample reads four
# small files per matching process, so the cost stays far below a millisecond
# and the sampling thread stays under a percent of one core (measured per run
# in the samples count of the measurement).
SAMPLE_S: Final = 0.005
# A /proc/<pid>/fd entry of a socket reads "socket:[<inode>]".
SOCKET_LINK: Final = "socket:"
# No "Max address space" line at all (a kernel without it); kept as a word so a
# measurement can tell "no line" from "unlimited".
NO_LIMIT_LINE: Final = "-"
# PR_SET_NAME and the kernel both cut a comm at 15 characters plus the NUL.
COMM_MAX: Final = 15


def own_uid() -> int:
    """The real uid, or -1 where there is none (Windows): no /proc entry can match it."""
    return os.getuid() if sys.platform != "win32" else -1


def own_pids() -> Iterator[int]:
    """Every pid in /proc that belongs to this uid; nothing at all off Linux."""
    if sys.platform == "win32":
        return
    uid = own_uid()
    try:
        entries = list(PROC.iterdir())
    except OSError:
        return
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != uid:
                continue
        except OSError:
            continue
        yield int(entry.name)


def comm_of(folder: Path) -> str | None:
    """The comm of /proc/<pid>, or None once the process is gone."""
    try:
        return (folder / "comm").read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return None


def vm_values(status: str) -> dict[str, int]:
    """VmPeak and VmHWM in KiB out of the text of /proc/<pid>/status."""
    found: dict[str, int] = {}
    for line in status.splitlines():
        key, _, rest = line.partition(":")
        fields = rest.split()
        if key in {"VmPeak", "VmHWM"} and fields and fields[0].isdigit():
            found[key] = int(fields[0])
    return found


def status_threads(status: str) -> int | None:
    """The Threads: line of /proc/<pid>/status, or None."""
    for line in status.splitlines():
        key, _, rest = line.partition(":")
        if key == "Threads" and rest.strip().isdigit():
            return int(rest.strip())
    return None


def task_state(stat: str) -> str | None:
    """The state letter of a /proc/<pid>/stat text, after the command in parentheses."""
    _, close, rest = stat.rpartition(")")
    fields = rest.split()
    return fields[0] if close and fields else None


def address_space_limit(limits_text: str) -> str:
    """The soft "Max address space" of /proc/<pid>/limits: unlimited, a byte count, or - when absent."""
    for line in limits_text.splitlines():
        if line.startswith("Max address space"):
            fields = line.removeprefix("Max address space").split()
            if fields and (fields[0] == "unlimited" or fields[0].isdigit()):
                return fields[0]
    return NO_LIMIT_LINE


def socket_fds(folder: Path) -> int | None:
    """The descriptors of /proc/<pid>/fd that point at a socket, or None when the folder cannot be read.

    None is the honest answer to "the process may hold sockets we cannot see";
    it is not zero. A descriptor that is closed between the listing and the
    readlink is simply gone and counts as no socket.
    """
    try:
        entries = list((folder / "fd").iterdir())
    except OSError:
        return None
    count = 0
    for entry in entries:
        try:
            target = entry.readlink()
        except OSError:
            continue
        if str(target).startswith(SOCKET_LINK):
            count += 1
    return count


@dataclass(slots=True)
class PeakSampler:
    """Threads, running threads, processes, VmPeak, VmHWM and socket descriptors of every <comm> of this uid.

    Used as a context manager: the sampling thread starts on enter and is
    joined on exit, so every field is final once the with block is left.

    samples counts how often a matching process was read, not how often the
    thread woke up: a measurement with a high samples count really saw the
    child, and samples 0 says the sampler never found it (a red measurement,
    not a green one). fd_readable is true once /proc/<pid>/fd of a matching
    process could be listed at least once.
    """

    comm: str
    interval_s: float = SAMPLE_S
    threads_peak: int = 0
    running_peak: int = 0
    processes_peak: int = 0
    vmpeak_kb: int = 0
    vmhwm_kb: int = 0
    socket_fds_peak: int = 0
    fd_readable: bool = False
    samples: int = 0
    as_limits: set[str] = field(default_factory=set)
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def __post_init__(self) -> None:
        if not self.comm or len(self.comm) > COMM_MAX:
            msg = f"comm must be 1 to {COMM_MAX} characters, the kernel cuts it there: {self.comm!r}"
            raise ValueError(msg)

    def __enter__(self) -> "PeakSampler":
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
        """One pass over /proc; every peak only grows."""
        seen = 0
        for pid in own_pids():
            folder = PROC / str(pid)
            if comm_of(folder) != self.comm:
                continue
            try:
                status = (folder / "status").read_text(encoding="ascii", errors="replace")
                limits = (folder / "limits").read_text(encoding="ascii", errors="replace")
                tasks = list((folder / "task").iterdir())
            except OSError:
                continue
            seen += 1
            self.samples += 1
            running = 0
            for task in tasks:
                try:
                    if task_state((task / "stat").read_text(encoding="ascii", errors="replace")) == "R":
                        running += 1
                except OSError:
                    continue
            values = vm_values(status)
            self.threads_peak = max(self.threads_peak, status_threads(status) or 0)
            self.running_peak = max(self.running_peak, running)
            self.vmpeak_kb = max(self.vmpeak_kb, values.get("VmPeak", 0))
            self.vmhwm_kb = max(self.vmhwm_kb, values.get("VmHWM", 0))
            self.as_limits.add(address_space_limit(limits))
            count = socket_fds(folder)
            if count is not None:
                self.fd_readable = True
                self.socket_fds_peak = max(self.socket_fds_peak, count)
        self.processes_peak = max(self.processes_peak, seen)
