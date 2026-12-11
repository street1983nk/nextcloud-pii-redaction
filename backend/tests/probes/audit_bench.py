"""Test-only probe for plan 02-33: what does the server guard cost for an event it does not decide?

    python -I audit_bench.py <out.json> <mode>              mode: plain | guard

An audit hook cannot be removed, so the two runs are two processes: one without
the guard and one with it. The event this measures (``pii.bench``) lies outside
offline.NETWORK_EVENTS, which is the case that happens again and again in a
server (import, open, exec, compile); the guard has to leave it alone before it
does any other work. ``target_calls`` is the proof of that: in the guard run the
target function must not be asked a single time.

The answer is written as <out.json>.tmp and renamed. Exit 2 on wrong arguments,
otherwise 0.
"""

import json
import os
import sys
import time

from pii_redaction_backend import offline

MODES = ("plain", "guard")
EVENTS = 100_000
TARGET_CALLS: list[str] = []


def _target() -> tuple[str, int] | None:
    """Must never be called in this probe; every call is counted and reported."""
    TARGET_CALLS.append("asked")
    return "nextcloud.invalid", 443


def _blocked(event: str) -> None:
    """Must never be called either: pii.bench is not a network event."""
    TARGET_CALLS.append(f"blocked {event}")


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in MODES:
        return 2
    out, mode = argv
    if mode == "guard":
        offline.install_server_network_guard(_target, _blocked)
    started = time.perf_counter()
    for _ in range(EVENTS):
        sys.audit("pii.bench", None)
    elapsed_ms = round((time.perf_counter() - started) * 1000)
    answer = {
        "mode": mode,
        "events": EVENTS,
        "ms": elapsed_ms,
        "target_calls": len(TARGET_CALLS),
        "guard_installed": offline.guard_installed(),
    }
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle, sort_keys=True)
    os.replace(temporary, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
