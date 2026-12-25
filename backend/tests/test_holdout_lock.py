"""The test session cannot read the sealed holdout (T-04-14, plan 04-29).

conftest.py installs an audit hook at the start of the session that refuses every
open, listing and glob below the plaintext folder of the holdout, at the default
place beside the tree and under PII_TESTSET_DIR as it stood when the session
began. These cases hold that with a positive control (a refused path raises the
lock error, not FileNotFoundError: the operating system was never asked) and a
counter control (the same folder name below tmp_path stays usable).

None of the cases touches an existing entry of the real holdout: at the default
place they aim at a child that does not exist, so a broken lock would end in
FileNotFoundError and still read nothing. Every case first asks whether the lock
is active and covers the place, so a missing lock turns red before any call.

Since plan 04-31 the session also writes the locked folders into the lock
variable of the vault (ci/eval/holdout.py), so a child process of a test inherits
the lock: plain_folder() of the vault refuses them even to a named reader. The
child case below runs ci/corpus/local_manifest.py on a prepared test set in
tmp_path, with and without that variable.
"""

import glob
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests import conftest

#: A name that never lies in the holdout: the cases below aim at it, not at a real entry.
ABSENT = "kein-eintrag-04-29"


def vault() -> ModuleType:
    """ci/eval/holdout.py, the one place that names the plaintext folder and its lock variable."""
    return conftest.ci_module("eval/holdout")


def default_folder() -> Path:
    """The plaintext folder of the holdout at the default place, as the session locked it."""
    return conftest.REPO_ROOT.parent / "pii-testset" / conftest.holdout_plain_name()


def locked_places() -> list[Path]:
    """Where a case aims: below the default place, and the folder under PII_TESTSET_DIR when it was set."""
    places = [default_folder() / ABSENT]
    named = conftest.holdout_lock_testset()
    if named is not None:
        places.append(named / conftest.holdout_plain_name())
    return places


def assert_locked(place: Path) -> None:
    """The lock is active and covers this place; checked before anything is opened."""
    assert conftest.holdout_lock_active(), conftest.holdout_lock_reason()
    assert conftest.holdout_lock_covers(place), place


def test_the_lock_is_active_outside_the_image_and_names_the_default_place() -> None:
    if os.environ.get("PII_IN_CONTAINER") == "1":
        pytest.skip("the image carries no ci/, so the lock has no folder name there")
    assert conftest.holdout_lock_active(), conftest.holdout_lock_reason()
    wanted = os.path.normcase(os.path.realpath(default_folder()))
    assert wanted in conftest.holdout_locked_folders()


def test_opening_a_file_in_the_locked_folder_raises_the_lock_error_and_not_file_not_found() -> None:
    target = default_folder() / ABSENT
    assert_locked(target)
    with pytest.raises(conftest.HoldoutLocked) as raised:
        target.open("rb")
    # The lock error and not the answer of the operating system: the file does not exist.
    assert raised.type is conftest.HoldoutLocked
    assert not isinstance(raised.value, FileNotFoundError)
    assert "T-04-14" in str(raised.value)
    with pytest.raises(conftest.HoldoutLocked):
        target.read_bytes()


@pytest.mark.parametrize("index", [0, 1])
def test_listing_and_globbing_the_locked_folder_raise_the_lock_error(index: int) -> None:
    places = locked_places()
    if index >= len(places):
        pytest.skip("PII_TESTSET_DIR was not set when the session began")
    place = places[index]
    assert_locked(place)
    with pytest.raises(conftest.HoldoutLocked):
        os.scandir(place)
    with pytest.raises(conftest.HoldoutLocked):
        os.listdir(place)
    with pytest.raises(conftest.HoldoutLocked):
        list(place.glob("*"))
    with pytest.raises(conftest.HoldoutLocked):
        glob.glob(str(place / "*"))
    with pytest.raises(conftest.HoldoutLocked):
        glob.glob("*", root_dir=place)


def test_a_path_with_dot_dot_segments_into_the_locked_folder_is_refused() -> None:
    folder = default_folder()
    detour = folder.parent / "documents" / ".." / folder.name / ABSENT / ".." / ABSENT
    assert_locked(folder / ABSENT)
    with pytest.raises(conftest.HoldoutLocked):
        detour.open("rb")
    with pytest.raises(conftest.HoldoutLocked):
        os.scandir(detour)
    # Relative to the working directory, the same refusal.
    relative = os.path.relpath(folder / ABSENT)
    with pytest.raises(conftest.HoldoutLocked):
        open(relative, "rb")  # noqa: SIM115 - the plain builtin on a relative path is the case


def test_the_same_folder_name_below_tmp_path_stays_usable(tmp_path: Path) -> None:
    """Counter control: only the locked places are refused, not the name."""
    assert conftest.holdout_lock_active(), conftest.holdout_lock_reason()
    folder = tmp_path / conftest.holdout_plain_name()
    folder.mkdir()
    (folder / "gold.jsonl").write_text("{}\n", encoding="utf-8", newline="\n")

    assert not conftest.holdout_lock_covers(folder)
    assert (folder / "gold.jsonl").read_text(encoding="utf-8") == "{}\n"
    assert [entry.name for entry in os.scandir(folder)] == ["gold.jsonl"]
    assert [path.name for path in folder.glob("*")] == ["gold.jsonl"]


# -- the lock reaches child processes (plan 04-31) ------------------------------------------------


def test_the_lock_takes_the_folder_name_from_the_vault() -> None:
    if os.environ.get("PII_IN_CONTAINER") == "1":
        pytest.skip("the image carries no ci/, so the lock has no folder name there")
    assert conftest.holdout_lock_active(), conftest.holdout_lock_reason()
    assert conftest.holdout_plain_name() == vault().PLAIN_DIRNAME


def test_the_session_hands_the_locked_folders_to_child_processes() -> None:
    if os.environ.get("PII_IN_CONTAINER") == "1":
        pytest.skip("the image carries no ci/, so the lock has no folder name there")
    named = os.environ.get(vault().PLAIN_LOCK_VAR, "")
    handed = set(vault().plain_locked_folders())

    assert named, "the session did not set the lock variable of the vault"
    assert os.path.normcase(os.path.realpath(default_folder())) in handed
    testset = conftest.holdout_lock_testset()
    if testset is not None:
        assert os.path.normcase(os.path.realpath(testset / conftest.holdout_plain_name())) in handed
    # The variable and the audit hook name the same folders.
    assert handed == set(conftest.holdout_locked_folders())


def local_manifest_child(testset: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """ci/corpus/local_manifest.py on a prepared test set, in a child process of its own."""
    tool = conftest.CI_ROOT / "corpus" / "local_manifest.py"
    return subprocess.run(  # noqa: S603 - fixed interpreter and a script of this repository
        [sys.executable, "-I", str(tool), str(testset)],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )


def test_a_child_process_of_a_named_reader_inherits_the_lock(tmp_path: Path) -> None:
    held = vault()
    testset = tmp_path / "testset"
    (testset / "documents").mkdir(parents=True)
    folder = testset / held.PLAIN_DIRNAME
    folder.mkdir()
    (folder / "de-hol-pdf_text-bescheid-01.pdf").write_bytes(b"prepared holdout document, not real")
    target = conftest.CI_ROOT / "corpus" / "local_manifest.json"
    before = target.read_bytes()
    inherited = os.environ.get(held.PLAIN_LOCK_VAR, "")
    locked_env = {**os.environ, held.PLAIN_LOCK_VAR: os.pathsep.join(part for part in (inherited, str(folder)) if part)}

    locked = local_manifest_child(testset, locked_env)

    assert locked.returncode == 2, locked.stdout + locked.stderr
    assert "PlainLocked" in locked.stderr
    assert "LOCAL-MANIFEST-FILE" not in locked.stdout

    # Counter control: without the variable the same child passes the lock and fails at another,
    # named place (the files of the real manifest do not lie in the prepared test set).
    free_env = {name: value for name, value in os.environ.items() if name != held.PLAIN_LOCK_VAR}
    free = local_manifest_child(testset, free_env)

    assert free.returncode == 2, free.stdout + free.stderr
    assert "PlainLocked" not in free.stderr
    assert "abgewiesen" in free.stderr
    # Neither run wrote the manifest of the tree.
    assert target.read_bytes() == before
