"""Test-only probe for L-02-19 (plan 02-40): can a jailed child make a network socket and address a datagram?

    python -I raw_socket.py <out.json> <canary_port> <payload_len>

Standard library only, no import of the package: the probe stands for a parser
that was taken over. Every call goes through syscall(2) with the number of this
architecture (SYSCALL_NUMBERS), not through the socket module. That is the
point of the probe: CPython cuts the family of socket.socket() to a C int
before it reaches the kernel, so only a raw syscall keeps the upper bits of the
register set, and the upper bits are what a filter comparing the whole 64 bit
register misses while the kernel, reading the family as int, still hands out
the socket. An unknown machine is exit 2, never a guessed number.

The answer holds words and numbers only:

    sockets   per family (inet, inet6, packet, netlink) and variant (plain, upper:
              the family with UPPER_BITS set) the word ("ok" or the errno name)
              and the descriptor number socket() gave (-1 where it refused)
    send      sendto, sendmsg and sendmmsg of one datagram to 127.0.0.1:<canary_port>,
              each with the word and the bytes the kernel took; target names the
              socket they went through: the IPv4 socket of the plain family, else
              the one with upper bits, else an AF_UNIX datagram socket (where the
              kernel answers the IPv4 address with an errno of its own; a filter
              answers EACCES before it looks at the descriptor), else -1
    unix      socket(AF_UNIX) and socketpair(AF_UNIX, SOCK_STREAM), and on the pair
              send (the glibc function, which is sendto without an address on
              amd64 and arm64), sendto without an address and sendmsg without a
              name, each with the word and the bytes; received counts what the
              other end of the pair read
    machine, canary_port, payload_len

The payload is a fixed canary text with no document content (CANARY_TEXT),
cut or repeated to payload_len. It is never written into the answer: the rule
of L-02-15 (owner 11.12.2026) keeps canary values out of the CI output in clear
text, and the comparison runs over the byte count the canary server received.

The answer is written as <out.json>.tmp and renamed. Exit 2 on wrong arguments,
an unknown machine and Windows, otherwise 0. Every descriptor the probe got is
closed before it ends.
"""

import ctypes
import errno
import json
import os
import platform
import sys
from typing import Any, Final

SYS_SOCKET: Final = "socket"
SYS_SENDTO: Final = "sendto"
SYS_SOCKETPAIR: Final = "socketpair"
SYS_SENDMSG: Final = "sendmsg"
SYS_SENDMMSG: Final = "sendmmsg"
# By uname machine: asm/unistd_64.h for x86_64, the generic table for aarch64.
SYSCALL_NUMBERS: Final[dict[str, dict[str, int]]] = {
    "x86_64": {
        SYS_SOCKET: 41,
        SYS_SENDTO: 44,
        SYS_SOCKETPAIR: 53,
        SYS_SENDMSG: 46,
        SYS_SENDMMSG: 307,
    },
    "aarch64": {
        SYS_SOCKET: 198,
        SYS_SENDTO: 206,
        SYS_SOCKETPAIR: 199,
        SYS_SENDMSG: 211,
        SYS_SENDMMSG: 269,
    },
}

AF_UNIX: Final = 1
FAMILIES: Final[dict[str, int]] = {"inet": 2, "inet6": 10, "packet": 17, "netlink": 16}
VARIANTS: Final = ("plain", "upper")
# Set above the int the kernel reads: the low 32 bits stay the family.
UPPER_BITS: Final = 1 << 32
SOCK_STREAM: Final = 1
SOCK_DGRAM: Final = 2
LOOPBACK: Final = bytes((127, 0, 0, 1))
SOCKADDR_IN_LEN: Final = 16
MAX_PORT: Final = 65535
MAX_PAYLOAD: Final = 1024
NO_FD: Final = -1
READ_CHUNK: Final = 65536
CANARY_TEXT: Final = b"L-02-19 canary datagram, test text only, no document content. "


class IoVec(ctypes.Structure):
    """struct iovec."""

    _fields_ = (("iov_base", ctypes.c_void_p), ("iov_len", ctypes.c_size_t))


class MsgHdr(ctypes.Structure):
    """struct msghdr of glibc on 64 bit Linux (msg_iovlen and msg_controllen are size_t)."""

    _fields_ = (
        ("msg_name", ctypes.c_void_p),
        ("msg_namelen", ctypes.c_uint32),
        ("msg_iov", ctypes.POINTER(IoVec)),
        ("msg_iovlen", ctypes.c_size_t),
        ("msg_control", ctypes.c_void_p),
        ("msg_controllen", ctypes.c_size_t),
        ("msg_flags", ctypes.c_int),
    )


class MMsgHdr(ctypes.Structure):
    """struct mmsghdr: msg_len is what the kernel took for this message."""

    _fields_ = (("msg_hdr", MsgHdr), ("msg_len", ctypes.c_uint))


def parse(argv: list[str]) -> tuple[str, int, int] | None:
    """The answer path, the canary port and the payload length, or None for anything else."""
    if len(argv) != 3 or not argv[0].startswith("/"):
        return None
    port_text, length_text = argv[1], argv[2]
    if not all(text.isascii() and text.isdigit() for text in (port_text, length_text)):
        return None
    port, length = int(port_text), int(length_text)
    if not (1 <= port <= MAX_PORT and 1 <= length <= MAX_PAYLOAD):
        return None
    return argv[0], port, length


def numbers_for(machine: str) -> dict[str, int] | None:
    """The syscall numbers of this uname machine, or None where the probe knows none."""
    return SYSCALL_NUMBERS.get(machine)


def sockaddr_in(port: int, byteorder: str) -> bytes:
    """struct sockaddr_in for 127.0.0.1:port; the family in host order, the port in network order."""
    order = "little" if byteorder == "little" else "big"
    return FAMILIES["inet"].to_bytes(2, order) + port.to_bytes(2, "big") + LOOPBACK + bytes(8)


def payload(length: int) -> bytes:
    """CANARY_TEXT cut or repeated to length bytes."""
    return (CANARY_TEXT * (length // len(CANARY_TEXT) + 1))[:length]


def _name(number: int) -> str:
    return errno.errorcode.get(number, f"errno_{number}")


class Raw:
    """syscall(2) with the numbers of one machine; every call answers (code, word)."""

    def __init__(self, numbers: dict[str, int]) -> None:
        self._numbers = numbers
        self._libc: Any = ctypes.CDLL(None, use_errno=True)
        self._libc.syscall.restype = ctypes.c_long
        self._libc.send.restype = ctypes.c_ssize_t
        self._libc.send.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)

    def call(self, name: str, *args: int) -> tuple[int, str]:
        ctypes.set_errno(0)
        code = int(self._libc.syscall(ctypes.c_long(self._numbers[name]), *(ctypes.c_long(arg) for arg in args)))
        if code < 0:
            return code, _name(ctypes.get_errno())
        return code, "ok"

    def send(self, fd: int, data: Any, length: int) -> tuple[int, str]:
        """The glibc send(): on amd64 and arm64 it is sendto with no address."""
        ctypes.set_errno(0)
        code = int(self._libc.send(fd, data, length, 0))
        if code < 0:
            return code, _name(ctypes.get_errno())
        return code, "ok"


def _bytes_of(code: int, word: str) -> int:
    return code if word == "ok" else 0


def _message(data: Any, length: int, name: Any, name_len: int) -> tuple[MsgHdr, IoVec]:
    vector = IoVec(ctypes.addressof(data), length)
    header = MsgHdr()
    header.msg_name = ctypes.addressof(name) if name is not None else None
    header.msg_namelen = name_len
    header.msg_iov = ctypes.pointer(vector)
    header.msg_iovlen = 1
    return header, vector


def socket_words(raw: Raw, fds: list[int]) -> dict[str, dict[str, dict[str, object]]]:
    """socket(family | variant, SOCK_DGRAM, 0) per family and variant; every descriptor goes to fds."""
    section: dict[str, dict[str, dict[str, object]]] = {}
    for family, value in FAMILIES.items():
        section[family] = {}
        for variant in VARIANTS:
            domain = value | UPPER_BITS if variant == "upper" else value
            code, word = raw.call(SYS_SOCKET, domain, SOCK_DGRAM, 0)
            if word == "ok":
                fds.append(code)
            section[family][variant] = {"word": word, "fd": code if word == "ok" else NO_FD}
    return section


def _send_target(raw: Raw, sockets: dict[str, dict[str, dict[str, object]]], fds: list[int]) -> tuple[str, int]:
    for variant in VARIANTS:
        entry = sockets["inet"][variant]
        if entry["word"] == "ok":
            return f"inet_{variant}", int(str(entry["fd"]))
    code, word = raw.call(SYS_SOCKET, AF_UNIX, SOCK_DGRAM, 0)
    if word == "ok":
        fds.append(code)
        return "unix_fallback", code
    return "none", NO_FD


def send_words(
    raw: Raw, sockets: dict[str, dict[str, dict[str, object]]], port: int, data: Any, length: int, fds: list[int]
) -> dict[str, object]:
    """sendto, sendmsg and sendmmsg of one datagram each to 127.0.0.1:port."""
    target, fd = _send_target(raw, sockets, fds)
    address = ctypes.create_string_buffer(sockaddr_in(port, sys.byteorder), SOCKADDR_IN_LEN)
    code, word = raw.call(SYS_SENDTO, fd, ctypes.addressof(data), length, 0, ctypes.addressof(address), SOCKADDR_IN_LEN)
    sendto = {"word": word, "bytes": _bytes_of(code, word)}
    header, _vector = _message(data, length, address, SOCKADDR_IN_LEN)
    code, word = raw.call(SYS_SENDMSG, fd, ctypes.addressof(header), 0)
    sendmsg = {"word": word, "bytes": _bytes_of(code, word)}
    many = (MMsgHdr * 1)()
    many_header, _many_vector = _message(data, length, address, SOCKADDR_IN_LEN)
    many[0].msg_hdr = many_header
    code, word = raw.call(SYS_SENDMMSG, fd, ctypes.addressof(many), 1, 0)
    messages = code if word == "ok" else 0
    sendmmsg = {"word": word, "bytes": int(many[0].msg_len) if messages == 1 else 0, "messages": messages}
    return {"target": target, "sendto": sendto, "sendmsg": sendmsg, "sendmmsg": sendmmsg}


def _drain(fd: int) -> int:
    """What the other end of the pair can read right now, without waiting."""
    if fd == NO_FD:
        return 0
    os.set_blocking(fd, False)
    total = 0
    while True:
        try:
            chunk = os.read(fd, READ_CHUNK)
        except BlockingIOError:
            return total
        if not chunk:
            return total
        total += len(chunk)


def unix_words(raw: Raw, data: Any, length: int, fds: list[int]) -> dict[str, object]:
    """socket and socketpair of AF_UNIX, and the three ways to send on the pair without an address."""
    code, word = raw.call(SYS_SOCKET, AF_UNIX, SOCK_DGRAM, 0)
    if word == "ok":
        fds.append(code)
    pair = (ctypes.c_int * 2)(NO_FD, NO_FD)
    _, pair_word = raw.call(SYS_SOCKETPAIR, AF_UNIX, SOCK_STREAM, 0, ctypes.addressof(pair))
    near, far = (pair[0], pair[1]) if pair_word == "ok" else (NO_FD, NO_FD)
    fds.extend(fd for fd in (near, far) if fd != NO_FD)
    sent, sent_word = raw.send(near, data, length)
    to, to_word = raw.call(SYS_SENDTO, near, ctypes.addressof(data), length, 0, 0, 0)
    header, _vector = _message(data, length, None, 0)
    msg, msg_word = raw.call(SYS_SENDMSG, near, ctypes.addressof(header), 0)
    return {
        "socket": {"word": word},
        "socketpair": {"word": pair_word},
        "send": {"word": sent_word, "bytes": _bytes_of(sent, sent_word)},
        "sendto_no_address": {"word": to_word, "bytes": _bytes_of(to, to_word)},
        "sendmsg": {"word": msg_word, "bytes": _bytes_of(msg, msg_word)},
        "received": _drain(far),
    }


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None:
        return 2
    numbers = numbers_for(platform.machine())
    if numbers is None or sys.platform == "win32":
        return 2
    out, port, length = parsed
    raw = Raw(numbers)
    data = ctypes.create_string_buffer(payload(length), length)
    fds: list[int] = []
    try:
        sockets = socket_words(raw, fds)
        answer = {
            "machine": platform.machine(),
            "canary_port": port,
            "payload_len": length,
            "sockets": sockets,
            "send": send_words(raw, sockets, port, data, length, fds),
            "unix": unix_words(raw, data, length, fds),
        }
    finally:
        for fd in fds:
            os.close(fd)
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
