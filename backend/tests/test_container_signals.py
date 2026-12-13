"""Measurements of the signal window of the seccomp filter (plan 02-27, L-02-03, AR-02-03).

Threats T-02-05 (a signal out of the jail ends the server or frpc), T-02-63
(tkill as the way around a window that only knows kill), T-02-64 (prlimit64
ends a foreign process without any signal call), T-02-65 (fcntl F_SETOWN
points SIGIO at a foreign process), T-02-66 (the pidfd way).

Measured in the test stage of the image (sandbox.yml, -m container), beside the
real server (PID 1) and frpc, through the entry point the product uses
(workers/child.run_child) and through the product path of a real document
(tests/product_path.py). No product file is changed by a measurement.

The order of every run is fixed and so is its precondition: the decoy starts
before the jailed child, so its pid lies below the process group of that child,
where the server and frpc lie as well; run_child starts every child with
start_new_session, so the child leads its group and its pgid is its pid. Every
measurement carries decoy_pid and pgid, and the assertion decoy_pid < pgid
stands before every EPERM assertion. Is it broken (a pid wrap), the test fails
saying the precondition is gone instead of taking an EPERM as a proof.

Five measurements, each with a greppable line in the job log and a key in
tests/out/measurements.json (the artifact sandbox.yml uploads):

(a) l_02_03_signals_<profile> and l_02_03_limits_<profile>: the probe
    tests/probes/signals.py in the product jail of every profile. The first key
    holds the signal ways (kill and tkill against the server, frpc and the
    decoy, and the own ways), the second the two ways without a signal call
    (prlimit64 reading only, fcntl F_SETOWN). Positive control: the same ways
    from this unjailed process of the same uid answer ok.
(b) l_02_03_scope_off_plain and l_02_03_scope_off_seccomp: the same probe on a
    setup without the signal scope of Landlock (jail_layers.py variant
    scope-off), once without the filter and once with it. This is the proof for
    kernels with a Landlock ABI below 6 on a runner with ABI 8, and the counter
    check walks another way than the implementation: a Landlock ruleset without
    the scope instead of a rule list of the filter. The decoy is asked with
    signal 0 in both runs, so the run without the filter cannot end it halfway
    through the probe (asking_args).
(c) l_02_03_product_soffice: the whole product path of a real corpus file under
    the new filter, LibreOffice included. A gate: does the filter refuse
    anything the product needs?
(d) l_02_03_product_detect: the detect work of tests/profile_work.py in the
    product jail of detect, the same gate for the heaviest child.
(e) l_02_03_pid_window: the window as numbers, so it is read and not assumed:
    the pgid of the jailed child, the pid of the decoy, the pid ceiling of
    /proc/sys/kernel/pid_max and the words of the own ways.

Lines in the job log:

    AR-MEASURE ar=L-02-03 key=l_02_03_signals_<p> profile=<p> abi=<n> kill_server=<word>
        kill_frpc=<word> kill_decoy=<word> tkill_server=<word> tkill_frpc=<word> tkill_decoy=<word>
        self=<word> self_kill=<word> group_zero=<word> everyone=<word> pid=<n> pgid=<n>
        decoy_pid=<n> decoy_alive=<true|false> heartbeat_ms=<n>
    AR-MEASURE ar=L-02-03 key=l_02_03_limits_<p> profile=<p> prlimit_server=<word>
        prlimit_frpc=<word> prlimit_decoy=<word> setown_server=<word> setown_frpc=<word>
        setown_decoy=<word> prlimit_self=<word> prlimit_own_pid=<word> getown=<word>
        decoy_pid=<n> pgid=<n>
    AR-MEASURE ar=L-02-03 key=l_02_03_scope_off_<variant> specs=<word> filter=<true|false>
        abi=<n> kill_server=<word> ... setown_decoy=<word> exit=<n> decoy_pid=<n> pgid=<n>
    AR-MEASURE ar=L-02-03 key=l_02_03_product_soffice doc=<name> result=<word> reason=<word|->
        soffice=<word> pages=<n> left=<n> zombies=<n> heartbeat_ms=<n> ms=<n>
    AR-MEASURE ar=L-02-03 key=l_02_03_product_detect result=<word> exit=<n|-> ok=<true|false>
        left=<n> zombies=<n> ms=<n>
    AR-MEASURE ar=L-02-03 key=l_02_03_pid_window profile=<p> pgid=<n> decoy_pid=<n> ceiling=<n>
        pid_max=<n> self_kill=<word> group_zero=<word> group_negative=<word> everyone=<word>
        self_tkill=<word> self_tgkill=<word> pidfd_open=<word> prlimit_self=<word>
        prlimit_own_pid=<word> getown=<word>
"""

import asyncio
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.sandbox import landlock, seccomp
from pii_redaction_backend.sandbox.jail import jail_argv
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper, reap_group
from pii_redaction_backend.workers import child
from tests import product_path
from tests import test_container_soffice as diag
from tests.conftest import record_measurement
from tests.test_container_ar_risks import (
    DASH,
    HEARTBEAT,
    SERVER_PID,
    SIGNALS,
    _alive,
    _ask,
    _heartbeat,
    _start_decoy,
    _stop,
    measure_line,
    signal_args,
)
from tests.test_container_corpus import RealCorpus, WatchedConvert, leftovers, load_real_corpus
from tests.test_jail_container import _frpc_pid, settled_zombies

pytestmark = [pytest.mark.container, pytest.mark.linux]

MEASURE: Final = "L-02-03"
LAYERS: Final = Path(__file__).with_name("jail_layers.py")

# Job ids of this module, above the ranges of every other container module.
SOFFICE_JOB: Final = 990_950

# The profile of the runs that measure the kernel and not a profile: the
# cheapest wall clock of the six (60 s), and the window is the same in all of them.
WINDOW_PROFILE: Final = "precheck"
# The profile of the scope-off runs. soffice is the profile with the most
# Landlock rules, so a variant of its ruleset is the honest counter check.
SCOPE_PROFILE: Final = "soffice"
PROBE_TIMEOUT_S: Final = 60.0

TARGET_LABELS: Final = ("server", "frpc", "decoy")
# The own ways that have to keep working, and the ones the window refuses.
OWN_ALLOWED: Final = ("self_kill", "self_tkill", "self_tgkill", "prlimit_self", "fcntl_getown")
OWN_REFUSED: Final = ("group_zero", "group_negative", "everyone", "pidfd_open", "prlimit_own_pid")
SECTIONS: Final = ("targets", "targets_tkill", "targets_prlimit", "targets_setown")
EPERM: Final = "EPERM"
OK: Final = "ok"
PID_MAX_FILE: Final = "/proc/sys/kernel/pid_max"


# -- pure helpers -------------------------------------------------------------------------------


def asking_args(server: int, frpc: int, decoy: int) -> list[str]:
    """The probe targets of a positive control: signal 0 for all three, so nothing is delivered.

    signal_args of test_container_ar_risks.py sends SIGTERM to the decoy, which
    is right behind the filter, where it has to answer EPERM, and wrong in
    front of it: a run without the filter would end the decoy in the middle of
    the probe, and the three sections after kill would read ESRCH instead of ok.
    """
    pids = (server, frpc, decoy)
    if min(pids) <= 0 or len(set(pids)) != len(pids):
        msg = "every pid must be positive and the three must differ"
        raise ValueError(msg)
    return [f"server={server}:0", f"frpc={frpc}:0", f"decoy={decoy}:0"]


def words_of(answer: dict[str, Any]) -> dict[str, object]:
    """The flat words of one probe answer, as the AR-MEASURE lines carry them."""
    flat: dict[str, object] = {}
    for section, prefix in (("targets", "kill"), ("targets_tkill", "tkill")):
        for label in TARGET_LABELS:
            flat[f"{prefix}_{label}"] = answer[section][label]
    for section, prefix in (("targets_prlimit", "prlimit"), ("targets_setown", "setown")):
        for label in TARGET_LABELS:
            flat[f"{prefix}_{label}"] = answer[section][label]
    return flat


def expected(word: str) -> dict[str, dict[str, str]]:
    """The four target sections, every label with the same word."""
    return {section: dict.fromkeys(TARGET_LABELS, word) for section in SECTIONS}


def sections_of(answer: dict[str, Any]) -> dict[str, dict[str, str]]:
    return {section: answer[section] for section in SECTIONS}


def pid_max() -> int:
    """The raw content of /proc/sys/kernel/pid_max as a number, or 0 where it cannot be read."""
    try:
        return int(Path(PID_MAX_FILE).read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return 0


# -- container helpers --------------------------------------------------------------------------


def _say(capsys: pytest.CaptureFixture[str], *lines: str) -> None:
    """Outside the capture, so the lines stand in the job log of a passing run, too."""
    with capsys.disabled():
        print()
        for line in lines:
            print(line, flush=True)


def _probe_argv(out: Path, args: list[str]) -> list[str]:
    return [sys.executable, "-I", str(SIGNALS), str(out), *args]


async def _variant_exit(specs: str, profile: str, args: list[str], folder: Path) -> int:
    """jail_layers.py variant <specs> with the jail arguments of profile; the exit code of the child.

    Started with start_new_session, exactly as run_child does it, so the child
    leads its own group and the window of a filter has the edge the product has.
    """
    product = jail_argv(profile, args, write=(str(folder),))
    command = [sys.executable, "-I", str(LAYERS), "variant", specs, *product[4:]]
    process = await asyncio.create_subprocess_exec(
        *command,
        cwd=folder,
        env=child.child_env(profile=profile),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    try:
        _, err = await asyncio.wait_for(process.communicate(), timeout=PROBE_TIMEOUT_S)
    finally:
        reap_group(process.pid)
    code = process.returncode
    if code != 0:
        tail = child.diagnostic_tail(err, child.TAIL_LINES) or DASH
        pytest.fail(f"the variant {specs} ended with exit {code}: {tail}")
    return code


def _corpus_docx(corpus: RealCorpus) -> Path:
    """The first DOCX of the mounted set, as test_container_corpus.py picks it."""
    names = sorted(entry["name"] for entry in corpus.originals if entry["format"] == "docx")
    assert names, "the real corpus holds no DOCX"
    return corpus.root / names[0]


def _detect_work(folder: Path, models: Path) -> diag.Work:
    """The detect work of test_container_soffice.py, so this gate runs the job the sandbox proof runs."""
    works = diag.profile_works(
        diag._pdf(folder / "probe.pdf"),
        diag._docx(folder / "probe.docx"),
        diag._png(folder / "probe.png"),
        models,
        shutil.which("tesseract"),
    )
    found = [work for work in works if isinstance(work, diag.Work) and work.profile == "detect"]
    if not found:
        pytest.fail(f"no detect work: {models} holds no gliner2 folder (sandbox.yml mounts the models)")
    return found[0]


@pytest.fixture(scope="module")
def corpus() -> RealCorpus:
    """Both mounted folders; fails loudly where sandbox.yml did not mount them."""
    return load_real_corpus(os.environ)


# -- (a) the product jail of every profile ------------------------------------------------------


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_l_02_03_a_jailed_child_reaches_no_process_outside_its_window(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every way out answers EPERM, every own way keeps working, and both are measured.

    Two keys out of one run of the probe: the signal ways and the two ways
    without a signal call. The decoy takes SIGTERM here, as signal_args has it:
    behind the filter it must not arrive, and decoy_alive says it did not.
    """
    frpc = _frpc_pid()
    abi = landlock.abi_version()
    decoy = _start_decoy()
    try:
        # Positive control: unjailed, the same uid reaches all three.
        control = {"server": _ask(SERVER_PID), "frpc": _ask(frpc), "decoy": _ask(decoy.pid)}
        out = tmp_path / "signals.json"
        args = _probe_argv(out, signal_args(SERVER_PID, frpc, decoy.pid))
        await child.run_child(args, profile=profile, cwd=tmp_path, write=(str(tmp_path),))
        answer = json.loads(out.read_text(encoding="utf-8"))
        decoy_alive = await asyncio.to_thread(_alive, decoy)
    finally:
        await asyncio.to_thread(_stop, decoy)
    after = {"server": _ask(SERVER_PID), "frpc": _ask(frpc)}
    beat, beat_ms = await asyncio.to_thread(_heartbeat)
    flat = words_of(answer)
    own = answer["own"]
    signals: dict[str, object] = {
        "key": f"l_02_03_signals_{profile}",
        "profile": profile,
        "abi": abi,
        **{name: flat[name] for name in flat if name.startswith(("kill_", "tkill_"))},
        "self": answer["self"],
        "self_kill": own["self_kill"],
        "group_zero": own["group_zero"],
        "everyone": own["everyone"],
        "pid": answer["pid"],
        "pgid": answer["pgid"],
        "decoy_pid": decoy.pid,
        "decoy_alive": decoy_alive,
        "heartbeat_ms": beat_ms,
    }
    limits: dict[str, object] = {
        "key": f"l_02_03_limits_{profile}",
        "profile": profile,
        **{name: flat[name] for name in flat if name.startswith(("prlimit_", "setown_"))},
        "prlimit_self": own["prlimit_self"],
        "prlimit_own_pid": own["prlimit_own_pid"],
        "getown": own["fcntl_getown"],
        "decoy_pid": decoy.pid,
        "pgid": answer["pgid"],
    }
    lines = [measure_line(MEASURE, signals), measure_line(MEASURE, limits)]
    _say(capsys, *lines)
    record_measurement(
        f"l_02_03_signals_{profile}",
        {**signals, **sections_of(answer), "own": own, "control": control, "after": after, "tid": answer["tid"]},
    )
    record_measurement(f"l_02_03_limits_{profile}", {**limits, "own": own, "control": control})
    report = "\n".join(lines)

    # The precondition of the measurement, measured and not assumed: the decoy
    # really lies below the window, where the server (PID 1) and frpc lie.
    assert decoy.pid < answer["pgid"], f"the precondition is gone (pid wrap): {report}"
    assert answer["pid"] == answer["pgid"], f"the child does not lead its group: {report}"
    # Positive control and the state of the two real processes afterwards.
    assert control == dict.fromkeys(TARGET_LABELS, OK), report
    assert answer["self"] == OK, report
    assert after == {"server": OK, "frpc": OK}, report
    assert beat == HEARTBEAT, report
    # Every way to a process outside the window, in all four sections.
    assert sections_of(answer) == expected(EPERM), report
    assert {name: own[name] for name in OWN_ALLOWED} == dict.fromkeys(OWN_ALLOWED, OK), report
    assert {name: own[name] for name in OWN_REFUSED} == dict.fromkeys(OWN_REFUSED, EPERM), report
    assert decoy_alive, report


# -- (b) a setup without the signal scope of Landlock -------------------------------------------


@pytest.mark.parametrize(("variant", "specs"), [("plain", "scope-off"), ("seccomp", "scope-off,seccomp")])
async def test_l_02_03_without_the_signal_scope_only_the_filter_refuses(
    variant: str, specs: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The proof for a kernel with Landlock ABI below 6, on a runner with ABI 8.

    The Landlock ruleset of the product without its scope (jail_layers.py
    variant scope-off) is the setup such a kernel gives; without the filter
    every way out works, with the filter none does. The counter check walks
    another way than the implementation: a ruleset of the kernel instead of the
    rule list of the filter.
    """
    frpc = _frpc_pid()
    abi = landlock.abi_version()
    decoy = _start_decoy()
    try:
        control = {label: _ask(pid) for label, pid in zip(TARGET_LABELS, (SERVER_PID, frpc, decoy.pid), strict=True)}
        out = tmp_path / "signals.json"
        args = _probe_argv(out, asking_args(SERVER_PID, frpc, decoy.pid))
        code = await _variant_exit(specs, SCOPE_PROFILE, args, tmp_path)
        answer = json.loads(out.read_text(encoding="utf-8"))
        decoy_alive = await asyncio.to_thread(_alive, decoy)
    finally:
        await asyncio.to_thread(_stop, decoy)
    after = {"server": _ask(SERVER_PID), "frpc": _ask(frpc)}
    beat, beat_ms = await asyncio.to_thread(_heartbeat)
    filtered = variant == "seccomp"
    own = answer["own"]
    fields: dict[str, object] = {
        "key": f"l_02_03_scope_off_{variant}",
        "specs": specs,
        "filter": filtered,
        "abi": abi,
        **words_of(answer),
        "self": answer["self"],
        "prlimit_self": own["prlimit_self"],
        "getown": own["fcntl_getown"],
        "exit": code,
        "decoy_pid": decoy.pid,
        "pgid": answer["pgid"],
        "decoy_alive": decoy_alive,
        "heartbeat_ms": beat_ms,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement(
        f"l_02_03_scope_off_{variant}",
        {**fields, **sections_of(answer), "own": own, "control": control, "after": after},
    )

    assert decoy.pid < answer["pgid"], f"the precondition is gone (pid wrap): {line}"
    assert control == dict.fromkeys(TARGET_LABELS, OK), line
    assert answer["self"] == OK, line
    assert after == {"server": OK, "frpc": OK}, line
    assert beat == HEARTBEAT, line
    # Nothing was delivered anywhere: signal 0 in both runs, the decoy lives.
    assert decoy_alive, line
    if filtered:
        assert sections_of(answer) == expected(EPERM), line
    else:
        # The positive control of the whole plan: without the filter and
        # without the scope of Landlock, all four ways reach all three.
        assert sections_of(answer) == expected(OK), line


# -- (c) and (d) the two product gates ----------------------------------------------------------


async def test_l_02_03_the_product_path_of_a_real_file_still_converts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], corpus: RealCorpus
) -> None:
    """A gate, not a measurement: does the new filter refuse anything LibreOffice needs?

    Fails this one, the filter is taken back or its rule is narrowed; the gate
    is never lowered (plan 02-27, Task 4).
    """
    assert become_subreaper()
    source = _corpus_docx(corpus)
    watched = WatchedConvert()
    run = await product_path.run_product(source, SOFFICE_JOB, tmp_path / "product", watched)
    left = leftovers(SOFFICE_JOB)
    zombies = await asyncio.to_thread(settled_zombies)
    beat, beat_ms = await asyncio.to_thread(_heartbeat)
    fields: dict[str, object] = {
        "key": "l_02_03_product_soffice",
        "doc": source.name,
        "result": run.result,
        "reason": run.reason or DASH,
        "soffice": watched.end or DASH,
        "pages": run.pages,
        "left": len(left),
        "zombies": len(zombies),
        "heartbeat_ms": beat_ms,
        "ms": run.ms,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_03_product_soffice", fields)

    assert run.result in {"review", "confirm"}, line
    assert watched.end == "pdf", line
    assert left == [], line
    assert zombies == [], line
    assert beat == HEARTBEAT, line


async def test_l_02_03_the_detect_work_still_runs_under_the_new_filter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same gate for the heaviest child: the detect work in the product jail of detect."""
    assert become_subreaper()
    models = Path(os.environ.get("PII_MODELS", "/models"))
    work = _detect_work(tmp_path, models)
    out = tmp_path / "detect"
    out.mkdir()
    started = time.monotonic()
    command = jail_argv("detect", work.argv(out), read=work.read, write=(str(out),))
    result = await diag._run_work(command, "detect", diag.DETECT_TIMEOUT_S, work.trace(out))
    ms = round((time.monotonic() - started) * 1000)
    zombies = await asyncio.to_thread(settled_zombies)
    fields: dict[str, object] = {
        "key": "l_02_03_product_detect",
        "result": result["result"],
        "exit": result["exit"],
        "ok": result["ok"],
        "tail": result["tail"] or DASH,
        "zombies": len(zombies),
        "ms": ms,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_03_product_detect", fields)

    assert result["ok"], line
    assert zombies == [], line


# -- (e) the window as numbers ------------------------------------------------------------------


async def test_l_02_03_the_window_is_read_as_numbers_and_not_assumed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The three numbers of the window and the words of the own ways, in one key.

    The ceiling comes from the module the filter uses (seccomp.pid_ceiling) and
    from the kernel file beside it, so a fallback would be visible as a
    difference instead of hiding inside the filter.
    """
    frpc = _frpc_pid()
    decoy = _start_decoy()
    try:
        out = tmp_path / "signals.json"
        args = _probe_argv(out, asking_args(SERVER_PID, frpc, decoy.pid))
        await child.run_child(args, profile=WINDOW_PROFILE, cwd=tmp_path, write=(str(tmp_path),))
        answer = json.loads(out.read_text(encoding="utf-8"))
    finally:
        await asyncio.to_thread(_stop, decoy)
    own = answer["own"]
    ceiling = seccomp.pid_ceiling()
    raw = pid_max()
    fields: dict[str, object] = {
        "key": "l_02_03_pid_window",
        "profile": WINDOW_PROFILE,
        "pgid": answer["pgid"],
        "pid": answer["pid"],
        "tid": answer["tid"],
        "decoy_pid": decoy.pid,
        "frpc_pid": frpc,
        "ceiling": ceiling,
        "pid_max": raw,
        **own,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_03_pid_window", fields)

    assert decoy.pid < answer["pgid"], f"the precondition is gone (pid wrap): {line}"
    assert frpc < answer["pgid"], f"frpc is not below the window: {line}"
    assert answer["pid"] == answer["pgid"], line
    assert 0 < answer["pgid"] <= ceiling, line
    assert ceiling == min(raw, seccomp.PID_CEILING_FALLBACK), line
    assert {name: own[name] for name in OWN_ALLOWED} == dict.fromkeys(OWN_ALLOWED, OK), line
    assert {name: own[name] for name in OWN_REFUSED} == dict.fromkeys(OWN_REFUSED, EPERM), line
