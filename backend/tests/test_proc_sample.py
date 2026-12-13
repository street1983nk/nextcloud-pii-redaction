"""The /proc peak sampler of tests/proc_sample.py, with its positive controls (specified in plan 02-34).

Every number the container measurements of L-02-13 and L-02-12 gate on comes
out of this sampler, so it is checked against children built here: one that
holds a known amount of memory, one that holds a socket, two that share a name.
The counter-probe asks for a name no process carries and must then find
nothing at all, because a sampler that quietly answers zero would turn every
gate of those plans green without measuring anything.

Linux only (/proc), and no container needed: the children are plain Python
processes of this interpreter.
"""

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Final

import pytest

from tests.proc_sample import PeakSampler, socket_fds

pytestmark = pytest.mark.linux

# PR_SET_NAME, so a child of this interpreter carries a comm of its own instead
# of "python", which the test process itself carries (no comm, no measurement).
PR_SET_NAME: Final = 15
# 15 characters, the most a comm holds; both names below stay inside it.
PROBE_COMM: Final = "procsampleprobe"
ABSENT_COMM: Final = "nosuchprobe4711"
# What the child really touches, so VmHWM rises with VmPeak; the test asks for
# less than this, because the interpreter itself is in the same numbers.
CHILD_MIB: Final = 50
CHILD_FLOOR_KB: Final = 40 * 1024
CHILD_HOLD_S: Final = 30.0
READY_S: Final = 20.0
# Long enough for many samples at 5 ms, short enough to keep the test quick.
WATCH_S: Final = 0.4
POLL_S: Final = 0.02

# The child renames itself instead of being copied to a file of that name: a
# copy of this interpreter outside its venv no longer finds its own library.
CHILD_SOURCE: Final = f"""
import ctypes, os, socket, sys, time
name, ready, seconds, kind = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
libc = ctypes.CDLL("libc.so.6", use_errno=True)
if libc.prctl({PR_SET_NAME}, name.encode("ascii"), 0, 0, 0) != 0:
    raise OSError(ctypes.get_errno(), "prctl PR_SET_NAME failed")
block = bytearray({CHILD_MIB} * 1024 * 1024)
for offset in range(0, len(block), 4096):
    block[offset] = 1
held = socket.socket(socket.AF_INET, socket.SOCK_STREAM) if kind == "socket" else None
with open(ready, "w", encoding="ascii") as handle:
    handle.write(str(os.getpid()))
time.sleep(seconds)
print(len(block), held is not None)
"""


def _start(ready: Path, kind: str) -> subprocess.Popen[bytes]:
    """One child that renames itself, takes CHILD_MIB, maybe holds a socket, then waits."""
    return subprocess.Popen(  # noqa: S603 - this interpreter with fixed arguments
        [sys.executable, "-I", "-c", CHILD_SOURCE, PROBE_COMM, str(ready), str(CHILD_HOLD_S), kind],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def _await_ready(child: subprocess.Popen[bytes], ready: Path) -> None:
    """The child wrote its marker; a child that died first fails the test with its stderr."""
    deadline = time.monotonic() + READY_S
    while time.monotonic() < deadline:
        if ready.exists():
            return
        if child.poll() is not None:
            _, err = child.communicate()
            pytest.fail(f"the probe child ended with {child.returncode}: {err.decode(errors='replace')[-800:]}")
        time.sleep(POLL_S)
    pytest.fail(f"the probe child wrote no marker within {READY_S} s")


def _end(children: list[subprocess.Popen[bytes]]) -> None:
    for child in children:
        child.kill()
    for child in children:
        child.communicate()


def _watch(comm: str, seconds: float = WATCH_S) -> PeakSampler:
    with PeakSampler(comm=comm) as sampler:
        time.sleep(seconds)
    return sampler


def test_the_sampler_reads_memory_threads_and_the_address_space_of_its_child(tmp_path: Path) -> None:
    """Positive control one: the child holds CHILD_MIB, and the sampler sees it while it runs."""
    ready = tmp_path / "ready"
    child = _start(ready, "plain")
    try:
        _await_ready(child, ready)
        sampler = _watch(PROBE_COMM)
    finally:
        _end([child])

    assert sampler.samples > 0, "the sampler never found the child"
    assert sampler.processes_peak == 1
    assert sampler.vmpeak_kb > CHILD_FLOOR_KB, sampler.vmpeak_kb
    assert sampler.vmhwm_kb > CHILD_FLOOR_KB, sampler.vmhwm_kb
    assert sampler.threads_peak >= 1
    assert sampler.fd_readable is True
    # Nothing in this child opens a socket, and the sampler says so instead of
    # saying nothing: the same zero the ocr measurement of plan 02-35 gates on.
    assert sampler.socket_fds_peak == 0
    assert sampler.as_limits == {"unlimited"}


def test_a_child_that_holds_a_socket_is_counted(tmp_path: Path) -> None:
    """Positive control two: the zero of socket_fds_peak is not a blind zero."""
    ready = tmp_path / "ready"
    child = _start(ready, "socket")
    try:
        _await_ready(child, ready)
        sampler = _watch(PROBE_COMM)
    finally:
        _end([child])

    assert sampler.samples > 0
    assert sampler.fd_readable is True
    assert sampler.socket_fds_peak >= 1, sampler.socket_fds_peak


def test_two_children_of_the_same_name_are_both_counted(tmp_path: Path) -> None:
    """Positive control three: processes_peak counts processes, not samples."""
    readies = [tmp_path / "ready-1", tmp_path / "ready-2"]
    children = [_start(path, "plain") for path in readies]
    try:
        for child, path in zip(children, readies, strict=True):
            _await_ready(child, path)
        sampler = _watch(PROBE_COMM)
    finally:
        _end(children)

    assert sampler.processes_peak == 2, sampler.processes_peak
    assert sampler.samples >= 2


def test_negative_a_name_no_process_carries_finds_nothing(tmp_path: Path) -> None:
    """The counter-probe: a running child of another name leaves every field at its start value."""
    ready = tmp_path / "ready"
    child = _start(ready, "socket")
    try:
        _await_ready(child, ready)
        sampler = _watch(ABSENT_COMM)
    finally:
        _end([child])

    assert sampler.samples == 0
    assert sampler.processes_peak == 0
    assert sampler.vmpeak_kb == 0
    assert sampler.vmhwm_kb == 0
    assert sampler.threads_peak == 0
    assert sampler.running_peak == 0
    assert sampler.socket_fds_peak == 0
    assert sampler.fd_readable is False
    assert sampler.as_limits == set()


def test_socket_fds_says_none_for_a_folder_it_cannot_read(tmp_path: Path) -> None:
    """A folder without /proc/<pid>/fd answers None, never 0: the honest answer of fd_readable."""
    assert socket_fds(tmp_path) is None
    assert socket_fds(Path(f"/proc/{os.getpid()}")) is not None


def test_the_comm_of_the_sampler_must_fit_the_kernel_field() -> None:
    """A name longer than the kernel keeps would never match, so it is a programming error."""
    with pytest.raises(ValueError, match="15 characters"):
        PeakSampler(comm="a" * 16)
    with pytest.raises(ValueError, match="15 characters"):
        PeakSampler(comm="")
