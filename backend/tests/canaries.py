"""The only place that reads the canary values of a container run (L-02-15, AR-02-15, T-02-46).

sandbox.yml hands the test process three dummies: PII_CANARY_SECRET (what the
server as PID 1 got as APP_SECRET), PII_CANARY_HP (what frpc got as
HP_SHARED_KEY) and PII_CANARY_KEY (what stands in /certs/frp/client.key). They
are made per run and have no rights anywhere, but the job log of a public
repository is readable for everyone, so a red step must not show them.

Hence this module: every read of those variables happens here, and everything
that leaves it for a log line, an assert text or an answer file goes through
digest(), the first DIGEST_CHARS hex characters of sha256.
tests/test_canary_hygiene.py holds the rule as an AST gate over backend/tests
and ci/ and knows this file as its one exception.

Why the digests exist at all: the plan check of 11.12.2026 found
test_container_smoke.py comparing the two environment values directly. Had that
assert failed, the pytest diff would have written both values into the public
log, which is what L-02-15 forbids. matches_environment() and
mismatch_message() replace it: the assert line carries a truth value, the
message carries digests only.
"""

import hashlib
import os
from collections.abc import Iterable
from pathlib import Path

import pytest

# What sandbox.yml sets for the container tests; nothing else is a canary.
CANARY_VARIABLES = ("PII_CANARY_SECRET", "PII_CANARY_HP", "PII_CANARY_KEY")
# The one comparison the container tests need: the secret the server got against the canary
# the tests got. The pair lives here so that no other file has to name a canary variable,
# which keeps a plain grep a second, independent check beside the AST gate.
SERVER_SECRET_PAIR = ("APP_SECRET", "PII_CANARY_SECRET")
DIGEST_CHARS = 16


def digest(value: str) -> str:
    """The fingerprint of a value: sha256, its first DIGEST_CHARS hex characters."""
    return hashlib.sha256(value.encode()).hexdigest()[:DIGEST_CHARS]


def digests(items: Iterable[str]) -> list[str]:
    """The sorted fingerprints of values, in the shape the probe answers them."""
    return sorted({digest(value) for value in items})


def _value(name: str) -> str:
    """One variable of the environment, or a failure that names the key and nothing else."""
    value = os.environ.get(name)
    if not value:
        pytest.fail(f"environment variable missing: {name} (sandbox.yml sets it)")
    return value


def values() -> list[str]:
    """The three canary values, in the order of CANARY_VARIABLES."""
    missing = [name for name in CANARY_VARIABLES if not os.environ.get(name)]
    if missing:
        pytest.fail(f"canary variables missing: {', '.join(missing)} (sandbox.yml sets them)")
    return [_value(name) for name in CANARY_VARIABLES]


def secret() -> str:
    """PII_CANARY_SECRET for signed_headers: the secret the server in this container got."""
    return _value("PII_CANARY_SECRET")


def write_file(path: Path, extra: Iterable[str] = ()) -> None:
    """The file the probe reads as its positive control: one value per line, never printed."""
    path.write_text("\n".join([*values(), *extra]) + "\n", encoding="utf-8")


def matches_environment(name: str, canary_name: str) -> tuple[bool, str, str]:
    """(both variables hold the same value, fingerprint of the first, fingerprint of the second)."""
    left, right = _value(name), _value(canary_name)
    return left == right, digest(left), digest(right)


def mismatch_message(name: str, canary_name: str) -> str:
    """The text of a failing comparison: the names and the fingerprints, never a value."""
    _, left, right = matches_environment(name, canary_name)
    return (
        f"{name} and {canary_name} hold different values: "
        f"sha256[:{DIGEST_CHARS}] {left} against {right} (AR-02-15: no value in a log)"
    )
