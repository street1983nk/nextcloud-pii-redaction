"""Switch off the hidden network calls of the detection libraries (RES-02).

Three libraries reach the internet on their own (RESEARCH Pitfalls 6 and 7):

- tldextract, called by the Presidio e-mail recognizer, fetches the Public
  Suffix List from publicsuffix.org and GitHub on its first use;
- huggingface_hub and transformers look for updates and send telemetry when a
  model is named by repository id;
- gliner2 always imports its cloud client (GLiNER2API); only its use can be
  forbidden, which an AST gate in the tests does.

configure() must run before the first Presidio, transformers or gliner2
import in a process: it sets the offline variables hard (not setdefault) and
replaces the module level extractor of tldextract by one without URLs and
without cache, which reads the snapshot that ships inside the package.

install_network_tripwire() adds an audit hook that ends every Python level
network step with PermissionError. It sees Python only; C code (LibreOffice,
libxml2) is covered by seccomp in the jail and by the --network none run of
plan 02-22. It is never installed in the server process: the server talks to
Nextcloud. It belongs in detection children and tests. Nothing is logged.

install_server_network_guard() is the same wall for the server process, with
exactly one gap: the host and the port of the configured Nextcloud address
(L-02-04, owner 2026-12-11; T-02-44 was accepted in plan 02-10 because a hook
without that gap would break the only connection the container needs). Read
decide() for what passes and what does not.
"""

import os
import socket
import sys
import threading
import time
import types
from collections.abc import Callable, Mapping
from typing import Final

OFFLINE_ENV: Final[Mapping[str, str]] = types.MappingProxyType(
    {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        # An empty value is an empty URL list in tldextract 5.4.0.
        "TLDEXTRACT_PUBLIC_SUFFIX_LIST_URLS": "",
    }
)

NETWORK_EVENTS: Final = frozenset(
    {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto", "urllib.Request"}
)


def configure() -> None:
    """Offline variables and a tldextract without URLs and cache; safe to call twice."""
    for key, value in OFFLINE_ENV.items():
        os.environ[key] = value
    import tldextract.tldextract as extractor_module

    extractor_module.TLD_EXTRACTOR = extractor_module.TLDExtract(
        suffix_list_urls=(), cache_dir=None, fallback_to_snapshot=True
    )


def _tripwire(event: str, _args: tuple[object, ...]) -> None:
    if event in NETWORK_EVENTS:
        msg = "network access is not allowed in this process"
        raise PermissionError(msg)


def install_network_tripwire() -> None:
    """From now on every Python network step of this process fails. Cannot be undone."""
    sys.addaudithook(_tripwire)


# -- the guard of the server process (L-02-04, AR-02-04, T-02-44) -----------------------

# What decide() answers. Words, so that a test reads what it checks.
ALLOW: Final = "allow"
BLOCK: Final = "block"

# How long one resolution of the Nextcloud host is good for. A connection to an
# address that is not in it is not blocked right away: decide() resolves once
# more without the cache first (see below), so this value only decides how often
# the resolver is asked, never whether a real connection gets through.
RESOLVE_TTL_S: Final = 60.0

GUARD_MESSAGE: Final = "the server process may only reach the configured Nextcloud address"

# A target function answers (host, port) of the configured Nextcloud address, or
# None when there is none. nc.nextcloud_target is the one in the product; this
# module takes it as an argument because it may not import urllib, httpx or
# nc_py_api (tests/test_boundary.py).
Target = Callable[[], tuple[str, int] | None]

_RESOLVED: dict[str, tuple[float, frozenset[str]]] = {}
# Resolving asks socket.getaddrinfo, which raises the very event the hook reads.
# The flag is per thread, so a resolution of one thread never opens the wall for
# another one.
_LOCAL = threading.local()

_GUARD_INSTALLED = False
_TARGET: Target | None = None
_ON_BLOCK: Callable[[str], None] | None = None
_LISTEN_HOST = ""


def guard_installed() -> bool:
    """Whether this process carries the server guard (tests check that they do not)."""
    return _GUARD_INSTALLED


def forget_resolutions() -> None:
    """Drop the cached resolutions (tests start from a known state)."""
    _RESOLVED.clear()


def _word(value: object) -> str:
    """A host as a comparable word: bytes decoded, IPv6 brackets off, case folded; "" when it is none."""
    if isinstance(value, bytes):
        try:
            value = value.decode("ascii")
        except UnicodeDecodeError:
            return ""
    if not isinstance(value, str):
        return ""
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return value.casefold()


def _resolve_host(host: str, port: int) -> frozenset[str]:
    """Every address the host stands for right now; an empty set when it stands for none."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return frozenset()
    return frozenset(str(info[4][0]) for info in found if info[4])


def _resolved(host: str, port: int, *, fresh: bool = False) -> frozenset[str]:
    """The addresses of the host, from the cache unless it is old or fresh is asked for.

    The key holds the raw NEXTCLOUD_URL as well, so a changed address never
    answers from the stand of the old one.
    """
    key = f"{os.environ.get('NEXTCLOUD_URL', '')}|{host}|{port}"
    now = time.monotonic()
    if not fresh:
        seen = _RESOLVED.get(key)
        if seen is not None and now - seen[0] < RESOLVE_TTL_S:
            return seen[1]
    _LOCAL.resolving = True
    try:
        addresses = _resolve_host(host, port)
    finally:
        _LOCAL.resolving = False
    _RESOLVED[key] = (now, addresses)
    return addresses


def decide(event: str, args: tuple[object, ...], target: Target, *, listen_host: str = "") -> str:
    """ALLOW or BLOCK for one audit event. A decision only: nothing is installed, nothing is logged.

    - an event outside NETWORK_EVENTS passes before any other work; target is
      not even asked for it (the hook runs for every audit event of the process)
    - ``socket.connect`` to a path is allowed: that is AF_UNIX, the way HaRP and
      uvicorn talk (/tmp/exapp.sock), and it never leaves the host. It stays
      allowed even without a configured address, because it is not a network step
    - ``socket.getaddrinfo`` is allowed for the host of the configured address
      and for listen_host, the host this process listens on: a named APP_HOST is
      resolved while uvicorn binds, and blocking that would stop the server from
      starting (T-02-44 again, from the other side). Compared case folded and
      without IPv6 brackets
    - ``socket.connect`` is allowed for the configured port together with an
      address the host resolves to. Does the address not fit the cached stand,
      the host is resolved once more without the cache and judged again: Docker
      and DNS hand out new addresses while the server runs, and a stale stand
      must not break the one connection the container needs
    - everything else is blocked: a foreign host, a foreign port, a foreign
      address, ``socket.sendto``, ``socket.gethostbyname``, ``urllib.Request``
    - without a usable address (empty or unreadable NEXTCLOUD_URL) every network
      step is blocked: fail closed, and no request would have worked anyway
    """
    if event not in NETWORK_EVENTS:
        return ALLOW
    address = args[1] if len(args) > 1 else None
    if event == "socket.connect" and isinstance(address, str | bytes):
        return ALLOW
    where = target()
    if where is None:
        return BLOCK
    host, port = _word(where[0]), where[1]
    if not host or not isinstance(port, int) or port <= 0:
        return BLOCK
    if event == "socket.getaddrinfo":
        asked = _word(args[0] if args else None)
        return ALLOW if asked and asked in {host, _word(listen_host)} else BLOCK
    if event != "socket.connect":
        return BLOCK
    if not isinstance(address, tuple) or len(address) < 2:
        return BLOCK
    peer, peer_port = _word(address[0]), address[1]
    if not peer or peer_port != port:
        return BLOCK
    if peer in _resolved(host, port):
        return ALLOW
    return ALLOW if peer in _resolved(host, port, fresh=True) else BLOCK


def _guard(event: str, args: tuple[object, ...]) -> None:
    if event not in NETWORK_EVENTS:
        return
    # The resolution of decide() asks socket.getaddrinfo itself and would end up here again.
    if getattr(_LOCAL, "resolving", False):
        return
    target = _TARGET
    if target is not None and decide(event, args, target, listen_host=_LISTEN_HOST) == ALLOW:
        return
    if _ON_BLOCK is not None:
        _ON_BLOCK(event)
    raise PermissionError(GUARD_MESSAGE)


def install_server_network_guard(target: Target, on_block: Callable[[str], None], *, listen_host: str = "") -> None:
    """Every Python network step of this process that does not go to the configured address now fails.

    Cannot be undone: ``sys.addaudithook`` has no counterpart. That is why this
    function may only be called in two places, ``main.py`` for the server
    process and a probe under ``tests/probes/`` that is a process of its own and
    ends right after; a test process that installed it would break every later
    socket of the suite. tests/test_server_guard.py holds the two gates that keep
    it there. ``install_network_tripwire`` above stays as it is for the detection
    children: they have no gap at all, because they talk to nobody.

    ``on_block`` is called once per blocked event, before the PermissionError,
    and gets the name of the event and nothing else: a log line of the server
    must not carry an address, a host, a port or a URL (ALLOWED_EXTRA in logs.py,
    main._blocked_network). ``listen_host`` is the host this process listens on
    (APP_HOST); see decide(). The hook is installed at most once per process,
    while target, on_block and listen_host are set on every call.

    Not covered: a foreign host that resolves to the allowed address, and a
    NEXTCLOUD_URL that somebody changed (T-02-90, accepted). Both need control
    over the environment AppAPI sets, and whoever has that controls the
    container anyway.
    """
    global _GUARD_INSTALLED, _TARGET, _ON_BLOCK, _LISTEN_HOST
    _TARGET = target
    _ON_BLOCK = on_block
    _LISTEN_HOST = listen_host
    if _GUARD_INSTALLED:
        return
    sys.addaudithook(_guard)
    _GUARD_INSTALLED = True
