"""The class table of the leak zoo and the one way to name a marker of it in a test output.

ci/zoo/classes.json is the closed table of plan 04-02: 26 keys for the 22 leak
classes of success criterion 1 plus 3 counterparts that carry no class. Unlike
the position index fixtures of phase 3, no builder holds a second copy of that
table: the JSON is the source, every producer plan (04-10, 04-11, 04-13, 04-14,
04-15) reads it and writes only its own manifest fragment against it. That is
why this module has no AST mirror of a builder table; it reads the file.

A marker is the canary PIIKANARIE7Q4XZ9 plus Z plus six capitals. The Z keeps
the zoo apart from the phase 3 fixtures (P, D, O) while ci/canary.sh still
finds every marker by its canary. All markers have the same length and differ,
so none of them is a part of another: a raw search would otherwise report the
wrong class.

A marker never stands in the clear in an assert line or a message (T-04-04):
tests name it through fingerprint() only, which is the fingerprint of
tests/index_markers.py, value for value, so the two halves of the repository
name a leak the same way. tests/test_zoo_manifest.py holds that rule over this
module and over itself, with classes.json as its positive control.
"""

import functools
import json
from typing import Any, Final

from tests.conftest import CI_ENV, CI_ROOT
from tests.index_markers import CANARY, FINGERPRINT_CHARS, fingerprint

__all__ = ["CANARY", "CLASSES_JSON", "FINGERPRINT_CHARS", "classes", "fingerprint", "marker", "markers"]

CLASSES_JSON: Final = CI_ROOT / "zoo" / "classes.json"


@functools.cache
def _source() -> str:
    """The text of the table, read once per session.

    A missing table names the place and the variable instead of a bare errno 2:
    the test stage of the image carries no ci/ of its own, so the folder gets
    there as a mount that sandbox.yml names (see CI_ROOT in tests/conftest.py).
    It stays an OSError, because table_keys() in tests/test_zoo_class_proof.py
    catches exactly that at import and a different class would end the whole
    collection in the image with exit 2 before one container test ran.
    """
    try:
        return CLASSES_JSON.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"{CLASSES_JSON} is not there: the test stage of the image carries no ci/, "
            f"so sandbox.yml has to mount the folder and name it in {CI_ENV}"
        ) from exc


def classes() -> dict[str, dict[str, Any]]:
    """The entries of the table by key, in the order of the file.

    Parsed on every call on purpose: a caller gets its own objects, so nothing
    a test changes can reach the next test.
    """
    table = json.loads(_source())
    if table["canary"] != CANARY:
        raise ValueError("ci/zoo/classes.json names another canary than tests/index_markers.py")
    return {entry["key"]: entry for entry in table["entries"]}


def markers(key: str) -> dict[str, str]:
    """The markers of one key by slot; an unknown key is a KeyError, never a guess."""
    return classes()[key]["markers"]


def marker(key: str, slot: str) -> str:
    """One marker of one key; an unknown key or slot is a KeyError, never a guess."""
    return markers(key)[slot]
