"""The jail start program: argument rules, the order of the layers, fail closed, and on Linux the real limits."""

import ast
import errno
import json
import socket
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from pii_redaction_backend.sandbox import jail
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.seccomp import errno_action
from tests.conftest import BACKEND_ROOT
from tests.test_seccomp import CONTEXT, GROUP_CALLS, NUMBERS, FakeSeccomp

LINUX_ONLY = [pytest.mark.linux, pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")]
SOCKET_ROOT = "/tmp"  # noqa: S108 - the path under test, nothing is written there
JAIL_SOURCE = BACKEND_ROOT / "src" / "pii_redaction_backend" / "sandbox" / "jail.py"


class Recorder:
    """Every system call of the jail, in order; failures on request."""

    def __init__(
        self,
        *,
        landlock_abi: int = 6,
        seccomp_ok: bool = True,
        fail: str = "",
    ) -> None:
        self.calls: list[tuple[str, object]] = []
        self.abi = landlock_abi
        self.seccomp_ok = seccomp_ok
        self.fail = fail

    def _maybe_fail(self, name: str) -> None:
        if self.fail == name:
            raise OSError(1, name)

    def setrlimit(self, name: str, value: tuple[int, int]) -> None:
        self.calls.append(("setrlimit", (name, value)))
        self._maybe_fail(f"setrlimit:{name}")

    def raise_oom_score(self, value: int) -> None:
        self.calls.append(("oom", value))
        self._maybe_fail("oom")

    def prctl(self, option: int, value: int) -> None:
        self.calls.append(("prctl", (option, value)))
        self._maybe_fail("prctl")

    def landlock_abi(self) -> int:
        return self.abi

    def landlock_restrict(self, read: tuple[str, ...], write: tuple[str, ...], sockets: tuple[str, ...]) -> object:
        self.calls.append(("landlock", (read, write, sockets)))
        self._maybe_fail("landlock")
        return self.abi

    def seccomp_available(self) -> bool:
        return self.seccomp_ok

    def seccomp_install(self, deny_connect: bool) -> None:
        self.calls.append(("seccomp", deny_connect))
        self._maybe_fail("seccomp")

    def execv(self, path: str, args: list[str]) -> object:
        self.calls.append(("execv", (path, list(args))))
        self._maybe_fail("execv")
        return None

    def ops(self) -> jail.Ops:
        return jail.Ops(
            setrlimit=self.setrlimit,
            raise_oom_score=self.raise_oom_score,
            prctl=self.prctl,
            landlock_abi=self.landlock_abi,
            landlock_restrict=self.landlock_restrict,
            seccomp_available=self.seccomp_available,
            seccomp_install=self.seccomp_install,
            execv=self.execv,
        )

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.calls]

    def rlimits(self) -> dict[str, tuple[int, int]]:
        found: dict[str, tuple[int, int]] = {}
        for kind, value in self.calls:
            if kind == "setrlimit":
                name, limit = value  # type: ignore[misc]
                found[name] = limit
        return found


# -- arguments ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        ["unknown", "--", "/bin/true"],
        ["render", "/bin/true"],
        ["render", "--"],
        ["render", "--", "true"],
        ["render", "--read", "relative", "--", "/bin/true"],
        ["render", "--read", "--", "/bin/true"],
        ["render", "--other", "/x", "--", "/bin/true"],
        [],
    ],
)
def test_malformed_calls_end_with_2_and_start_nothing(argv: list[str]) -> None:
    recorder = Recorder()
    assert jail.main(argv, recorder.ops()) == jail.EXIT_USAGE
    assert recorder.calls == []


@pytest.mark.parametrize(
    "path",
    [
        "/nc_app_pii_redaction_backend_data",
        "/nc_app_pii_redaction_backend_data/state.db",
        "/nc_app_pii_redaction_backend_data/work",
        "/nc_app_pii_redaction_backend_data/work/../state.db",
        "/nc_app_pii_redaction_backend_data/models",
    ],
)
def test_a_write_path_on_the_volume_outside_work_is_refused(path: str) -> None:
    recorder = Recorder()
    assert jail.main(["render", "--write", path, "--", "/bin/true"], recorder.ops()) == jail.EXIT_USAGE
    assert recorder.calls == []


def test_a_write_path_below_work_is_accepted() -> None:
    recorder = Recorder()
    work = "/nc_app_pii_redaction_backend_data/work/7"
    assert jail.main(["render", "--write", work, "--", "/bin/true"], recorder.ops()) == jail.EXIT_LAYER_FAILED
    assert recorder.kinds()[-1] == "execv"


def test_jail_argv_names_the_profile_and_the_paths() -> None:
    argv = jail.jail_argv("soffice", ["/usr/bin/soffice", "x"], read=("/in",), write=("/out", "/work/lo-1"))
    assert argv[:4] == [sys.executable, "-I", "-m", "pii_redaction_backend.sandbox.jail"]
    assert argv[4:] == [
        "soffice",
        "--read",
        "/in",
        "--write",
        "/out",
        "--write",
        "/work/lo-1",
        "--",
        "/usr/bin/soffice",
        "x",
    ]
    with pytest.raises(ValueError, match="unknown sandbox profile"):
        jail.jail_argv("none", ["/bin/true"])


def test_jail_argv_round_trips_through_the_parser() -> None:
    argv = jail.jail_argv("render", ["/usr/bin/python3", "-I", "a"], read=("/src",), write=("/work",))
    call = jail.parse(argv[4:])
    assert call is not None
    assert call.profile is PROFILES["render"]
    assert call.read == ("/src",)
    assert call.write == ("/work",)
    assert call.command == ["/usr/bin/python3", "-I", "a"]


# -- order and fail closed ------------------------------------------------------------


def test_the_layers_come_in_the_fixed_order() -> None:
    recorder = Recorder()
    jail.main(["render", "--", "/usr/bin/python3", "-I", "x"], recorder.ops())
    kinds = recorder.kinds()
    first_other = kinds.index("oom")
    assert set(kinds[:first_other]) == {"setrlimit"}
    assert kinds[first_other:] == ["oom", "prctl", "landlock", "seccomp", "execv"]
    assert recorder.calls[first_other + 1] == ("prctl", (38, 1))
    assert recorder.calls[-1] == ("execv", ("/usr/bin/python3", ["/usr/bin/python3", "-I", "x"]))


# -- oom_score_adj (owner 14.12.2026 in AR-02-12, plan 02-41) -----------------------


def test_the_oom_score_adj_is_the_highest_value_the_kernel_takes() -> None:
    assert jail.OOM_SCORE_ADJ == 1000
    assert jail.OOM_SCORE_ADJ_PATH == "/proc/self/oom_score_adj"


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_every_profile_raises_the_oom_score_once_to_1000(name: str) -> None:
    recorder = Recorder()
    jail.main([name, "--", "/bin/true"], recorder.ops())
    assert [value for kind, value in recorder.calls if kind == "oom"] == [1000]


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_the_oom_score_comes_after_the_last_rlimit_and_before_every_lock(name: str) -> None:
    # Landlock closes /proc for the child, so the write must come before it;
    # the rlimits stay first, as the order test above fixes for render.
    recorder = Recorder()
    jail.main([name, "--", "/bin/true"], recorder.ops())
    kinds = recorder.kinds()
    last_rlimit = max(i for i, kind in enumerate(kinds) if kind == "setrlimit")
    oom = kinds.index("oom")
    assert last_rlimit < oom
    assert oom < kinds.index("prctl") < kinds.index("landlock") < kinds.index("seccomp") < kinds.index("execv")


def test_a_failed_oom_score_stops_the_start_before_any_lock() -> None:
    recorder = Recorder(fail="oom")
    assert jail.main(["detect", "--", "/bin/true"], recorder.ops()) == jail.EXIT_LAYER_FAILED
    kinds = recorder.kinds()
    assert "oom" in kinds
    assert not {"prctl", "landlock", "seccomp", "execv"} & set(kinds)


def test_a_wrong_read_back_value_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    # The system op raises ValueError for a read back that is no number; run()
    # treats ValueError like OSError. Recorded through a replaced op.
    recorder = Recorder()

    def unreadable(_value: int) -> None:
        recorder.calls.append(("oom", _value))
        raise ValueError("no number")

    ops = replace(recorder.ops(), raise_oom_score=unreadable)
    assert jail.main(["detect", "--", "/bin/true"], ops) == jail.EXIT_LAYER_FAILED
    assert "execv" not in recorder.kinds()
    assert "prctl" not in recorder.kinds()


@pytest.mark.skipif(sys.platform != "win32", reason="the refusal is the Windows branch of the system op")
def test_on_windows_the_system_op_raises_like_setrlimit() -> None:
    with pytest.raises(OSError, match="no oom_score_adj on Windows"):
        jail.system_ops().raise_oom_score(jail.OOM_SCORE_ADJ)


def test_the_limits_follow_the_profile_and_the_core_is_zero() -> None:
    recorder = Recorder()
    jail.main(["render", "--", "/bin/true"], recorder.ops())
    profile = PROFILES["render"]
    limits = recorder.rlimits()
    assert limits == {
        "RLIMIT_CPU": (profile.cpu_s, profile.cpu_s),
        "RLIMIT_FSIZE": (profile.file_size, profile.file_size),
        "RLIMIT_NOFILE": (profile.open_files, profile.open_files),
        "RLIMIT_AS": (profile.address_space, profile.address_space),
        "RLIMIT_CORE": (0, 0),
    }


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_no_profile_ever_sets_the_process_count(name: str) -> None:
    recorder = Recorder()
    jail.main([name, "--", "/bin/true"], recorder.ops())
    limits = recorder.rlimits()
    assert "RLIMIT_NPROC" not in limits
    assert limits["RLIMIT_CORE"] == (0, 0)
    assert ("RLIMIT_AS" in limits) is (PROFILES[name].address_space is not None)


def test_the_job_paths_are_added_to_the_profile_paths() -> None:
    recorder = Recorder()
    work = "/nc_app_pii_redaction_backend_data/work/3"
    jail.main(["soffice", "--read", "/in/src.docx", "--write", work, "--", "/usr/bin/soffice"], recorder.ops())
    (read, write, sockets) = next(value for kind, value in recorder.calls if kind == "landlock")  # type: ignore[misc]
    assert read == (*PROFILES["soffice"].read_paths, "/in/src.docx")
    assert write == (*PROFILES["soffice"].write_paths, work)
    assert sockets == (SOCKET_ROOT,)


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_only_libreoffice_gets_a_socket_path(name: str) -> None:
    recorder = Recorder()
    jail.main([name, "--", "/bin/true"], recorder.ops())
    (_, _, sockets) = next(value for kind, value in recorder.calls if kind == "landlock")  # type: ignore[misc]
    assert sockets == ((SOCKET_ROOT,) if name == "soffice" else ())


# Owner decisions 17.11.: soffice (secure-phase SOCKET-CONNECT), render,
# precheck and sanitize (R2, sandbox run of df2d2e5) reach no socket, the HaRP
# socket included. Owner 28.11.: detect too (sandbox run 46123496042 of 4fd4b05,
# its work ran with connect() refused, models loaded) and ocr, closed before
# Tesseract is in the image. index (plan 03-11) is born closed; its sandbox
# run under the refusal comes with the ladder of plan 03-14; index_ocr (plan
# 03-12) likewise. The nine of the leak checker (plan 05-01) are born closed too;
# their run under the refusal comes with the ladder of plan 05-16. No profile keeps connect().
CONNECT_REFUSED = frozenset(
    {
        *("soffice", "render", "precheck", "sanitize", "detect", "ocr", "index", "index_ocr"),
        *("leak_pypdf", "leak_pdfminer", "leak_pdfium", "leak_raw", "leak_render"),
        *("leak_images", "leak_export", "leak_judge", "check_request"),
    }
)
CONNECT_KEPT: frozenset[str] = frozenset()


def test_the_two_sets_cover_every_profile() -> None:
    assert set(PROFILES) == CONNECT_REFUSED | CONNECT_KEPT
    assert not CONNECT_REFUSED & CONNECT_KEPT


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_connect_is_refused_exactly_where_the_owner_decided(name: str) -> None:
    recorder = Recorder()
    jail.main([name, "--", "/bin/true"], recorder.ops())
    assert ("seccomp", name in CONNECT_REFUSED) in recorder.calls


@pytest.mark.parametrize("name", ["detect", "ocr"])
def test_negative_a_profile_without_the_flag_would_keep_connect(name: str) -> None:
    # Control for the test above: the jail hands on exactly the flag of the
    # profile, so the same call with deny_connect switched off installs the
    # filter without the refusal. No product profile looks like this any more.
    call = jail.parse([name, "--", "/bin/true"])
    assert call is not None
    kept, product = Recorder(), Recorder()
    jail.run(replace(call, profile=replace(call.profile, deny_connect=False)), kept.ops())
    jail.run(call, product.ops())
    assert ("seccomp", True) in product.calls
    assert ("seccomp", True) not in kept.calls
    assert ("seccomp", False) in kept.calls


def test_the_system_ops_hand_deny_connect_to_the_filter(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[bool] = []
    monkeypatch.setattr(jail.seccomp, "install_network_denylist", lambda *, deny_connect: seen.append(deny_connect))
    jail.system_ops().seccomp_install(True)
    jail.system_ops().seccomp_install(False)
    assert seen == [True, False]


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_the_filter_of_every_profile_keeps_the_child_in_its_group(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    # AR-02-01, run 46288391893: setsid() let three children of detect and of
    # soffice outlive the group kill. The real system op of the jail, with
    # libseccomp replaced by the recorder: setsid and setpgid refused with EPERM.
    fake = FakeSeccomp()
    monkeypatch.setattr(jail.seccomp, "_load", lambda: fake)
    jail.system_ops().seccomp_install(PROFILES[name].deny_connect)
    refuse = errno_action(errno.EPERM)
    for call in GROUP_CALLS:
        assert (refuse, NUMBERS[call], 0, []) in fake.rules, call
    assert f"load:{CONTEXT:#x}" in fake.calls


def test_the_jail_itself_never_changes_its_session_or_group() -> None:
    # The session comes from run_child (start_new_session: setsid() in the
    # forked child before the jail program starts), so the filter that refuses
    # setsid and setpgid is always loaded after it. The jail has no such call.
    tree = ast.parse(JAIL_SOURCE.read_text(encoding="utf-8"))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names |= {kw.arg for node in ast.walk(tree) if isinstance(node, ast.Call) for kw in node.keywords if kw.arg}
    assert not names & {"setsid", "setpgid", "setpgrp", "start_new_session", "process_group"}


def test_without_seccomp_the_child_still_starts() -> None:
    """The jail skips a layer the kernel does not offer; it never refuses the start itself.

    This is the jail's own behaviour and it stays. What changed with L-02-02
    (owner 2026-12-11, replaces D-02-11) lies one floor above: the runner
    refuses a DOCX or ODT task before the download when the probe says a layer
    is missing (runner.layers_complete, reason protection_missing). A PDF task
    still reaches this child, which is why the child must keep starting.
    """
    recorder = Recorder(seccomp_ok=False)
    jail.main(["render", "--", "/bin/true"], recorder.ops())
    assert "seccomp" not in recorder.kinds()
    assert recorder.kinds()[-1] == "execv"


def test_without_landlock_the_child_still_starts() -> None:
    """Same for Landlock: the child starts, the refusal for DOCX and ODT falls in the runner (L-02-02)."""
    recorder = Recorder(landlock_abi=0)
    jail.main(["render", "--", "/bin/true"], recorder.ops())
    assert "landlock" not in recorder.kinds()
    assert recorder.kinds()[-2:] == ["seccomp", "execv"]


@pytest.mark.parametrize(
    "failing", ["seccomp", "landlock", "prctl", "oom", "setrlimit:RLIMIT_CORE", "setrlimit:RLIMIT_CPU"]
)
def test_a_layer_that_fails_to_load_stops_the_start(failing: str) -> None:
    recorder = Recorder(fail=failing)
    assert jail.main(["render", "--", "/bin/true"], recorder.ops()) == jail.EXIT_LAYER_FAILED
    assert "execv" not in recorder.kinds()


def test_positive_control_the_same_call_without_a_failure_reaches_execv() -> None:
    recorder = Recorder()
    jail.main(["render", "--", "/bin/true"], recorder.ops())
    assert recorder.kinds()[-1] == "execv"


@pytest.mark.skipif(sys.platform.startswith("linux"), reason="the refusal is for systems without rlimits")
def test_off_linux_the_jail_refuses_to_start_anything() -> None:
    assert jail.main(["render", "--", "/bin/true"]) == jail.EXIT_LAYER_FAILED


def test_the_jail_names_preexec_fn_only_in_prose() -> None:
    tree = ast.parse(JAIL_SOURCE.read_text(encoding="utf-8"))
    names = [node.id for node in ast.walk(tree) if isinstance(node, ast.Name)]
    names += [node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)]
    names += [kw.arg for node in ast.walk(tree) if isinstance(node, ast.Call) for kw in node.keywords if kw.arg]
    assert "preexec_fn" not in names
    assert "preexec_fn" in (ast.get_docstring(tree) or "")


# -- the real jail on Linux ----------------------------------------------------------


def _jailed(profile: str, script: Path, tmp_path: Path) -> list[str]:
    read = (sys.base_prefix, sys.prefix, str(tmp_path))
    return jail.jail_argv(profile, [sys.executable, "-I", str(script)], read=read, write=(str(tmp_path),))


def _run_jail(argv: list[str]) -> int:
    import subprocess

    return subprocess.run(argv, env={"PATH": "/usr/bin:/bin"}, check=False, timeout=60).returncode  # noqa: S603


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_jail_sets_the_profile_limits(tmp_path: Path) -> None:
    # The child asks the kernel itself; /proc is outside its Landlock paths.
    out = tmp_path / "limits.json"
    script = tmp_path / "limits.py"
    script.write_text(
        "import json, resource\n"
        "names = ('RLIMIT_CPU', 'RLIMIT_FSIZE', 'RLIMIT_AS', 'RLIMIT_CORE', 'RLIMIT_NOFILE')\n"
        "seen = {n: list(resource.getrlimit(getattr(resource, n))) for n in names}\n"
        f"open({str(out)!r}, 'w').write(json.dumps(seen))\n",
        encoding="utf-8",
    )

    assert _run_jail(_jailed("precheck", script, tmp_path)) == 0

    seen = json.loads(out.read_text(encoding="utf-8"))
    profile = PROFILES["precheck"]
    assert seen["RLIMIT_CPU"] == [profile.cpu_s] * 2
    assert seen["RLIMIT_FSIZE"] == [profile.file_size] * 2
    assert seen["RLIMIT_AS"] == [profile.address_space] * 2
    assert seen["RLIMIT_CORE"] == [0, 0]
    assert seen["RLIMIT_NOFILE"] == [profile.open_files] * 2


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_jail_blocks_an_inet_socket_when_seccomp_is_there(tmp_path: Path) -> None:
    from pii_redaction_backend.sandbox import seccomp

    out = tmp_path / "socket.txt"
    script = tmp_path / "socket_probe.py"
    script.write_text(
        "import socket\n"
        "try:\n"
        "    socket.socket(socket.AF_INET, socket.SOCK_STREAM).close()\n"
        "    result = 'open'\n"
        "except PermissionError:\n"
        "    result = 'blocked'\n"
        f"open({str(out)!r}, 'w').write(result)\n",
        encoding="utf-8",
    )
    # Positive control: outside the jail the same script opens the socket.
    socket.socket(socket.AF_INET, socket.SOCK_STREAM).close()

    assert _run_jail(_jailed("precheck", script, tmp_path)) == 0

    expected = "blocked" if seccomp.available() else "open"
    assert out.read_text(encoding="utf-8") == expected
