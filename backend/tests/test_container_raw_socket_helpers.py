"""The parts of the L-02-19 measurement (plan 02-40) that run without the container.

The probe tests/probes/raw_socket.py and the pure helpers of
test_container_raw_socket.py are checked here on every machine, each rule with
a case that triggers it: the packing of sockaddr_in (a port in host order would
send the datagram to another port, and the canary would count 0 for the wrong
reason), the syscall table per machine (a wrong number calls another syscall),
the layout of struct msghdr and struct mmsghdr (a wrong offset sends nothing or
garbage) and the reading of an answer as open or refused.

The UDP canary is checked here as well, with a positive control: a datagram
sent from this process is counted with its bytes, and a run that sends nothing
counts 0. Without that a canary that never received would look like a filter
that refused.
"""

import ctypes
import importlib.util
import socket
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_container_raw_socket import (
    RAW_SOCKET,
    UdpCanary,
    classify,
    open_sockets,
    probe_fields,
    running_udp_canary,
    send_words,
    wait_for_datagrams,
)

# An answer of the probe as it comes back before the fix: the plain families
# refused by the filter, the variants with upper bits open where the kernel lets
# an unprivileged process have them.
BEFORE: dict[str, object] = {
    "machine": "x86_64",
    "canary_port": 40001,
    "payload_len": 64,
    "sockets": {
        "inet": {"plain": {"word": "EACCES", "fd": -1}, "upper": {"word": "ok", "fd": 3}},
        "inet6": {"plain": {"word": "EACCES", "fd": -1}, "upper": {"word": "ok", "fd": 4}},
        "packet": {"plain": {"word": "EACCES", "fd": -1}, "upper": {"word": "EPERM", "fd": -1}},
        "netlink": {"plain": {"word": "EACCES", "fd": -1}, "upper": {"word": "ok", "fd": 5}},
    },
    "send": {
        "target": "inet_upper",
        "sendto": {"word": "ok", "bytes": 64},
        "sendmsg": {"word": "ok", "bytes": 64},
        "sendmmsg": {"word": "ok", "bytes": 64, "messages": 1},
    },
    "unix": {
        "socket": {"word": "ok"},
        "socketpair": {"word": "ok"},
        "send": {"word": "ok", "bytes": 64},
        "sendto_no_address": {"word": "ok", "bytes": 64},
        "sendmsg": {"word": "ok", "bytes": 64},
        "received": 192,
    },
}


def _probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("raw_socket_probe", RAW_SOCKET)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# -- arguments -----------------------------------------------------------------------------------


def test_the_probe_takes_an_absolute_path_a_port_and_a_payload_length() -> None:
    assert _probe().parse(["/abs/out.json", "40001", "64"]) == ("/abs/out.json", 40001, 64)


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["/abs/out.json"],
        ["/abs/out.json", "40001"],
        ["/abs/out.json", "40001", "64", "extra"],
        ["relative.json", "40001", "64"],
        ["/abs/out.json", "0", "64"],
        ["/abs/out.json", "65536", "64"],
        ["/abs/out.json", "-1", "64"],
        ["/abs/out.json", "port", "64"],
        ["/abs/out.json", "40001", "0"],
        ["/abs/out.json", "40001", "1025"],
        ["/abs/out.json", "40001", "\uff16\uff14"],
    ],
)
def test_the_probe_refuses_wrong_arguments(argv: list[str]) -> None:
    assert _probe().parse(argv) is None


def test_the_probe_refuses_wrong_arguments_in_main_without_writing(tmp_path: Path) -> None:
    out = tmp_path / "answer.json"
    assert _probe().main([str(out), "0", "64"]) == 2
    assert not out.exists()


# -- the syscall table ---------------------------------------------------------------------------


def test_the_syscall_numbers_of_amd64_and_arm64() -> None:
    probe = _probe()
    names = (probe.SYS_SOCKET, probe.SYS_SENDTO, probe.SYS_SOCKETPAIR, probe.SYS_SENDMSG, probe.SYS_SENDMMSG)
    # asm/unistd_64.h of x86_64 and the generic table of aarch64.
    assert [probe.numbers_for("x86_64")[name] for name in names] == [41, 44, 53, 46, 307]
    assert [probe.numbers_for("aarch64")[name] for name in names] == [198, 206, 199, 211, 269]


@pytest.mark.parametrize("machine", ["riscv64", "i686", "AMD64", "arm64", ""])
def test_an_unknown_machine_has_no_numbers(machine: str) -> None:
    # AMD64 is what Windows says, arm64 what macOS says: neither is a Linux uname.
    assert _probe().numbers_for(machine) is None


def test_an_unknown_machine_is_exit_2_and_no_guess(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    probe = _probe()
    monkeypatch.setattr(probe.platform, "machine", lambda: "riscv64")
    monkeypatch.setattr(probe.sys, "platform", "linux")
    out = tmp_path / "answer.json"
    assert probe.main([str(out), "40001", "64"]) == 2
    assert not out.exists()


# -- what the probe sends ------------------------------------------------------------------------


def test_sockaddr_in_carries_the_port_in_network_order_on_both_byte_orders() -> None:
    probe = _probe()
    tail = bytes(8)
    # Port 0x1234 must read 12 34 whatever the host order; only the family follows the host.
    assert probe.sockaddr_in(0x1234, "little") == b"\x02\x00\x12\x34\x7f\x00\x00\x01" + tail
    assert probe.sockaddr_in(0x1234, "big") == b"\x00\x02\x12\x34\x7f\x00\x00\x01" + tail
    assert len(probe.sockaddr_in(40001, sys.byteorder)) == probe.SOCKADDR_IN_LEN


def test_struct_msghdr_and_mmsghdr_have_the_layout_of_64_bit_linux() -> None:
    probe = _probe()
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        pytest.skip("the probe runs on amd64 and arm64 only")
    # glibc on x86_64 and aarch64: msghdr 56 bytes, iovec 16, mmsghdr 64 with msg_len at 56.
    assert ctypes.sizeof(probe.MsgHdr) == 56
    assert probe.MsgHdr.msg_iov.offset == 16
    assert probe.MsgHdr.msg_flags.offset == 48
    assert ctypes.sizeof(probe.IoVec) == 16
    assert ctypes.sizeof(probe.MMsgHdr) == 64
    assert probe.MMsgHdr.msg_len.offset == 56


def test_the_payload_has_the_asked_length_and_no_document_content() -> None:
    probe = _probe()
    for length in (1, 64, probe.MAX_PAYLOAD):
        data = probe.payload(length)
        assert len(data) == length
        assert data == probe.CANARY_TEXT[:length] or data.startswith(probe.CANARY_TEXT)
    assert probe.payload(64) == probe.payload(64)


def test_the_upper_bits_lie_above_the_int_the_kernel_reads() -> None:
    probe = _probe()
    # The kernel reads the family as int: the variant must keep the low 32 bits and differ above them.
    for family in probe.FAMILIES.values():
        raised = family | probe.UPPER_BITS
        assert raised != family
        assert raised & 0xFFFFFFFF == family


# -- reading an answer ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "expected"),
    [("ok", "open"), ("EACCES", "refused"), ("EPERM", "refused"), ("EBADF", "refused"), ("maybe", "unknown")],
)
def test_classify_reads_a_word_as_open_or_refused(word: str, expected: str) -> None:
    assert classify(word) == expected


def test_open_sockets_names_every_family_and_variant_that_answered_ok() -> None:
    assert open_sockets(BEFORE) == ["inet_upper", "inet6_upper", "netlink_upper"]


def test_open_sockets_is_empty_where_every_call_was_refused() -> None:
    refused = {
        family: {variant: {"word": "EACCES", "fd": -1} for variant in ("plain", "upper")}
        for family in ("inet", "inet6", "packet", "netlink")
    }
    assert open_sockets({**BEFORE, "sockets": refused}) == []


def test_send_words_reads_the_three_ways() -> None:
    assert send_words(BEFORE) == {"sendto": "ok", "sendmsg": "ok", "sendmmsg": "ok"}


def test_probe_fields_are_one_flat_map_without_the_payload() -> None:
    fields = probe_fields(BEFORE)
    assert fields["inet_upper"] == "ok"
    assert fields["inet_upper_fd"] == 3
    assert fields["packet_upper"] == "EPERM"
    assert fields["send_target"] == "inet_upper"
    assert fields["sendmmsg_bytes"] == 64
    assert fields["unix_sendmsg"] == "ok"
    assert fields["unix_received"] == 192
    # Words and numbers only: nothing in there is longer than an errno name or a number.
    assert all(isinstance(value, int | str) and len(str(value)) <= 16 for value in fields.values())


# -- the UDP canary ------------------------------------------------------------------------------


def test_positive_control_the_canary_counts_a_datagram_and_its_bytes() -> None:
    with running_udp_canary() as canary:
        mark = canary.snapshot()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            sender.sendto(b"x" * 37, ("127.0.0.1", canary.port))
            sender.sendto(b"y" * 5, ("127.0.0.1", canary.port))
        assert wait_for_datagrams(canary, mark, 2, 5.0) == (2, 42)


def test_the_canary_counts_nothing_where_nothing_was_sent() -> None:
    with running_udp_canary() as canary:
        mark = canary.snapshot()
        assert wait_for_datagrams(canary, mark, 0, 0.3) == (0, 0)


def test_the_canary_stops_and_frees_its_port() -> None:
    canary = UdpCanary().start()
    port = canary.port
    assert port > 0
    canary.stop()
    # The port is free again: a fresh socket can bind it.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as again:
        again.bind(("127.0.0.1", port))
