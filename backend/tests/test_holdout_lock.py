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
"""

import glob
import os
from pathlib import Path

import pytest

from tests import conftest

#: A name that never lies in the holdout: the cases below aim at it, not at a real entry.
ABSENT = "kein-eintrag-04-29"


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
