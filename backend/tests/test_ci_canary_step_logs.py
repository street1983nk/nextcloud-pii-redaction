"""ci/canary.sh in its mode over the step logs of a workflow (plan 04-30, hint 5 of 04-SECURITY.md).

sandbox.yml and python.yml build and check the leak zoo, and every marker of the zoo
carries the canary of ci/lib.sh. Their steps tee what they print into a folder under
RUNNER_TEMP, and a last step hands that folder to ci/canary.sh. The mode runs without
the contract of ci/lib.sh (no Nextcloud stands in those jobs), takes the canary out of
ci/lib.sh as its one source, proves first that the canary stands in every control it
is given, and only then searches the logs for the canary and its hex form. A folder
without a log is a failure: a search over nothing proves nothing. The output carries
counts and file names, never a line that matched.

The cases run the real script through Git Bash (never the WSL bash of System32).
"""

import os
import subprocess
from pathlib import Path

from tests.conftest import REPO_ROOT
from tests.test_ci_hints import bash, lib_canary

CANARY_SH = REPO_ROOT / "ci" / "canary.sh"
#: The contract of ci/lib.sh and of the main mode; the step-log mode needs none of it.
CONTRACT = ("NC_URL", "NC_ROOT", "ADMIN_USER", "ADMIN_PASS", "CI_PASS", "BACKEND_CONTAINER", "HARP_CONTAINER")
#: A line that stands beside a leaked canary; the output must never repeat it.
CONTEXT = "Zeile mit Zusammenhang 4711"


def run_step_logs(*args: str | Path) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key not in CONTRACT}
    return subprocess.run(  # noqa: S603 - fixed bash and a script of this repository
        [bash(), CANARY_SH.as_posix(), "--step-logs", *(Path(arg).as_posix() for arg in args)],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )


def clean_logs(folder: Path) -> Path:
    folder.mkdir()
    (folder / "tests.log").write_text("4874 passed, 83 skipped\n", encoding="utf-8", newline="\n")
    (folder / "baseline.log").write_text("BASELINE-CONTROL part=ci found=198\n", encoding="utf-8", newline="\n")
    return folder


def control_file(folder: Path, *, with_canary: bool = True) -> Path:
    target = folder / "manifest.zoo.json"
    marker = f"{lib_canary()}ZABCDEF" if with_canary else "kein Marker"
    target.write_text(f'{{"marker": "{marker}"}}\n', encoding="utf-8", newline="\n")
    return target


def test_clean_step_logs_with_a_sound_control_pass_and_name_the_count(tmp_path: Path) -> None:
    logs = clean_logs(tmp_path / "step-logs")

    done = run_step_logs(logs, control_file(tmp_path))

    assert done.returncode == 0, done.stderr
    assert "files=2" in done.stdout
    assert "hits=0" in done.stdout


def test_the_mode_runs_without_the_contract_of_lib_sh(tmp_path: Path) -> None:
    """Without NC_URL and the rest, which ci/lib.sh demands the moment it is sourced.

    Counter control on the text: lib.sh does stop on a missing NC_URL, so a mode that
    sourced it would have failed here with exactly that message. The main mode is not
    started, because sourcing lib.sh creates ci/out/ in the checkout.
    """
    lib = (REPO_ROOT / "ci" / "lib.sh").read_text(encoding="utf-8")
    assert ': "${NC_URL:?NC_URL is required}"' in lib

    done = run_step_logs(clean_logs(tmp_path / "step-logs"), control_file(tmp_path))

    assert done.returncode == 0, done.stderr
    assert "is required" not in done.stderr


def test_a_log_with_the_canary_fails_and_names_the_file_but_not_the_line(tmp_path: Path) -> None:
    logs = clean_logs(tmp_path / "step-logs")
    (logs / "zoo-build.log").write_text(f"{CONTEXT} {lib_canary()}ZQWERTY\n", encoding="utf-8", newline="\n")

    done = run_step_logs(logs, control_file(tmp_path))

    said = done.stdout + done.stderr
    assert done.returncode == 1
    assert "zoo-build.log" in said
    assert CONTEXT not in said
    assert lib_canary() not in said


def test_a_log_with_the_hex_form_of_the_canary_fails(tmp_path: Path) -> None:
    logs = clean_logs(tmp_path / "step-logs")
    hexed = lib_canary().encode("ascii").hex()
    (logs / "dump.log").write_text(f"X'{hexed.upper()}'\n", encoding="utf-8", newline="\n")

    done = run_step_logs(logs, control_file(tmp_path))

    assert done.returncode == 1
    assert "dump.log" in done.stdout + done.stderr


def test_a_log_below_a_subfolder_is_searched_as_well(tmp_path: Path) -> None:
    logs = clean_logs(tmp_path / "step-logs")
    (logs / "deeper").mkdir()
    (logs / "deeper" / "inner.log").write_text(lib_canary() + "\n", encoding="utf-8", newline="\n")

    done = run_step_logs(logs, control_file(tmp_path))

    assert done.returncode == 1
    assert "inner.log" in done.stdout + done.stderr


def test_a_control_without_the_canary_fails_the_positive_control(tmp_path: Path) -> None:
    done = run_step_logs(clean_logs(tmp_path / "step-logs"), control_file(tmp_path, with_canary=False))

    assert done.returncode == 1
    assert "positive control failed" in done.stderr


def test_a_folder_as_control_is_searched_recursively(tmp_path: Path) -> None:
    controls = tmp_path / "zoo" / "files"
    controls.mkdir(parents=True)
    (controls / "a.pdf").write_bytes(b"%PDF-1.7 nothing here\n")
    (controls / "b.pdf").write_bytes(f"%PDF-1.7 ({lib_canary()}ZABCDEF) Tj\n".encode("ascii"))
    logs = clean_logs(tmp_path / "step-logs")

    assert run_step_logs(logs, tmp_path / "zoo").returncode == 0
    (controls / "b.pdf").write_bytes(b"%PDF-1.7 nothing either\n")
    failed = run_step_logs(logs, tmp_path / "zoo")
    assert failed.returncode == 1
    assert "positive control failed" in failed.stderr


def test_an_empty_or_missing_log_folder_fails(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()

    for folder in (empty, tmp_path / "missing"):
        done = run_step_logs(folder, control_file(tmp_path))
        assert done.returncode == 1, folder
        assert "step log folder" in done.stderr, folder


def test_the_mode_wants_a_folder_and_at_least_one_control(tmp_path: Path) -> None:
    done = run_step_logs(clean_logs(tmp_path / "step-logs"))

    assert done.returncode == 1
    assert "usage" in done.stderr
