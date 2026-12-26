"""No tracked file carries the full name of the owner, and the guard over it is awake (plan 04-41).

ci/owner_name_guard.py looks for the forms of the name through salted digests, so neither
the guard nor this module nor the digest file carries the name. This module asks three
questions and never prints an answer that could be a name:

    the tree        no tracked file carries a form in any view, except the eleven copyright
                    lines the owner decided on (C1, 25.12.2026); every package and every PDF
                    of the tree is really opened, and one that does not open is a finding
    the decoys      invented forms with a fresh salt, planted into every encoding and every
                    container the guard claims to see through; each one is found, and the
                    exception does not grow
    the name        where PII_OWNER_NAME_FILE names a file outside the tree, the digests
                    belong to it, and a plain search over the same views finds the same
                    places. Where it is not set, as on the runner, the case is green with
                    the warning OwnerNameRefusal, and red with PII_OWNER_NAME_REQUIRED=1:
                    a guard that could not judge says so and never looks like one that did.

The invented forms carry an umlaut on purpose, so the normalisation is part of every case.
"""

import base64
import bz2
import gzip
import io
import json
import lzma
import os
import secrets
import subprocess
import sys
import tarfile
import warnings
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import CI_ROOT, REPO_ROOT, ci_module
from tests.test_public_texts import tracked_files

SCRIPT = CI_ROOT / "owner_name_guard.py"
DIGEST_FILE = CI_ROOT / "owner_name_guard.json"
NAME_FILE_VAR = "PII_OWNER_NAME_FILE"
REQUIRED_VAR = "PII_OWNER_NAME_REQUIRED"
# Words of the invented name; as many of them are taken as the real form has words.
INVENTED = ("Lockvogel", "Häherfeld", "Musteramt", "Nordflur", "Ablage", "Zimmer", "Etage")
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
COUNTED = ("full", "short", "short_reversed", "first_last", "last_first")


def guard() -> ModuleType:
    return ci_module("owner_name_guard")


def tree() -> list[tuple[str, bytes]]:
    return [(path.relative_to(REPO_ROOT).as_posix(), path.read_bytes()) for path in tracked_files()]


def invented() -> Any:
    """An invented name with the word counts of the real forms."""
    counts = {kind: count for (count, _), kind in guard().load_digests().forms.items()}
    words = guard().words_of(" ".join(INVENTED[: counts["full"]]))
    return guard().Names(words, words[: counts["short"]])


def decoy_digests() -> Any:
    return guard().digests_of(invented(), secrets.token_bytes(32))


def full_text() -> str:
    return " ".join(INVENTED[: len(invented().full)])


def short_text() -> str:
    return " ".join(INVENTED[:2])


def package(members: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in members.items():
            target.writestr(name, data)
    return out.getvalue()


def tarball(members: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as target:
        for name, data in members.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            target.addfile(entry, io.BytesIO(data))
    return out.getvalue()


def ends_text() -> str:
    """The first and the last word of the invented name."""
    return f"{INVENTED[0]} {INVENTED[len(invented().full) - 1]}"


def orphaned(member: bytes) -> bytes:
    """A package in front of whose directory a packed member stands that the directory does not name."""
    hidden = package({"weg.txt": member})
    return hidden[: hidden.index(b"PK\x01\x02")] + package({"a.txt": b"nichts"})


def core_xml(text: str) -> bytes:
    return f"<?xml version='1.0'?><c><dc:creator>{text}</dc:creator></c>".encode()


def pdf(body: bytes) -> bytes:
    return b"%PDF-1.7\n1 0 obj\n" + body + b"\nendobj\n%%EOF\n"


def png(kind: bytes, body: bytes) -> bytes:
    chunk = len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    return b"\x89PNG\r\n\x1a\n" + chunk


def references(text: str) -> str:
    return "".join(f"&#x{ord(char):x};" for char in text)


def halves(text: str) -> str:
    """The text torn into two runs of Word in the middle of its second word."""
    cut = text.index(" ") + 4
    return f"<w:r><w:t>{text[:cut]}</w:t></w:r><w:r><w:t>{text[cut:]}</w:t></w:r>"


def wide(text: str) -> str:
    """The text in full width letters."""
    return "".join(chr(ord(char) + 0xFEE0) if "!" <= char <= "~" else char for char in text)


def flate(body: bytes) -> bytes:
    return b"<</Filter/FlateDecode>>\nstream\n" + zlib.compress(body) + b"\nendstream"


# Where a decoy hides, and what has to find it: the content of a file and the kind of form.
DECOYS: dict[str, tuple[Callable[[], bytes], str]] = {
    "utf-8 full": (lambda: f"Autor: {full_text()}.\n".encode(), "full"),
    "utf-8 short": (lambda: f"Autor: {short_text()}.\n".encode(), "short"),
    "upper case": (lambda: short_text().upper().encode(), "short"),
    "umlaut decomposed": (lambda: short_text().replace("ä", "a\u0308").encode(), "short"),
    "umlaut gone": (lambda: short_text().replace("ä", "a").encode(), "short"),
    "soft hyphen inside": (lambda: short_text().replace("vogel", "\u00advogel").encode(), "short"),
    "full width": (lambda: wide(short_text()).encode(), "short"),
    "latin-1": (lambda: short_text().encode("latin-1"), "short"),
    "hyphen": (lambda: short_text().replace(" ", "-").encode(), "short"),
    "dot": (lambda: short_text().replace(" ", ".").encode(), "short"),
    "underscore": (lambda: short_text().replace(" ", "_").encode(), "short"),
    "line break": (lambda: short_text().replace(" ", "\r\n  ").encode(), "short"),
    "reversed with comma": (lambda: ", ".join(reversed(INVENTED[:2])).encode(), "short_reversed"),
    "utf-16-le": (lambda: short_text().encode("utf-16-le"), "short"),
    "utf-16-le odd": (lambda: b"x" + short_text().encode("utf-16-le"), "short"),
    "utf-16-be": (lambda: short_text().encode("utf-16-be"), "short"),
    "utf-16-be odd": (lambda: b"x" + short_text().encode("utf-16-be"), "short"),
    "two runs": (lambda: f"<w:p xmlns:w='{W_NS}'>{halves(short_text())}</w:p>".encode(), "short"),
    "two elements": (lambda: f"<a>{INVENTED[0]}</a><b/><a>{INVENTED[1]}</a>".encode(), "short"),
    "references": (lambda: f"<a>{references(short_text())}</a>".encode(), "short"),
    "core.xml": (lambda: package({"docProps/core.xml": core_xml(full_text())}), "full"),
    "member name": (lambda: package({f"{short_text()}.txt": b""}), "short"),
    "package in a package": (
        lambda: package({"word/embeddings/a.xlsx": package({"docProps/core.xml": core_xml(full_text())})}),
        "full",
    ),
    "pdf octal": (
        lambda: pdf(b"<</Author(" + b"".join(b"\\%03o" % one for one in short_text().encode("latin-1")) + b")>>"),
        "short",
    ),
    "pdf utf-16 literal": (
        lambda: pdf(b"<</Author(" + b"\\376\\377" + short_text().encode("utf-16-be") + b")>>"),
        "short",
    ),
    "pdf hex": (
        lambda: pdf(b"<</Author<" + (b"\xfe\xff" + full_text().encode("utf-16-be")).hex().encode() + b">>>"),
        "full",
    ),
    "flate stream": (lambda: pdf(flate(b"<</T(" + short_text().encode("latin-1") + b")>>")), "short"),
    "base64": (lambda: base64.b64encode(f"{full_text()} und noch etwas mehr Text dahinter".encode()), "full"),
    "base64 wrapped": (lambda: base64.encodebytes(b"x" * 39 + b" " + full_text().encode() + b" " + b"y" * 40), "full"),
    "base64 of a package": (
        lambda: base64.b64encode(package({"docProps/core.xml": core_xml(full_text())})),
        "full",
    ),
    "first and last word": (lambda: f"von {ends_text()}\n".encode(), "first_last"),
    "last and first word": (lambda: ", ".join(reversed(ends_text().split())).encode(), "last_first"),
    "gzip": (lambda: gzip.compress(short_text().encode()), "short"),
    "second member of a gzip": (lambda: gzip.compress(b"nichts\n") + gzip.compress(short_text().encode()), "short"),
    "tar": (lambda: tarball({"a.docx": package({"docProps/core.xml": core_xml(full_text())})}), "full"),
    "tar in a gzip": (lambda: gzip.compress(tarball({"a.txt": short_text().encode()})), "short"),
    "member name of a tar": (lambda: gzip.compress(tarball({f"{short_text()}.txt": b""})), "short"),
    "package behind other bytes": (lambda: b"#!/bin/sh\n" + package({"a.txt": short_text().encode()}), "short"),
    "png tEXt": (lambda: png(b"tEXt", b"Author\x00" + short_text().encode("latin-1")), "short"),
    "png zTXt": (lambda: png(b"zTXt", b"Author\x00\x00" + zlib.compress(short_text().encode("latin-1"))), "short"),
    "png iTXt": (
        lambda: png(b"iTXt", b"Author\x00\x01\x00de\x00\x00" + zlib.compress(short_text().encode())),
        "short",
    ),
}
# The views only the raw bytes would show anyway must not carry the case alone.
NEEDS_VIEW = {
    "two runs": "markup",
    "references": "markup",
    "core.xml": "member",
    "package in a package": "member 0:member 0",
    "pdf octal": "literal",
    "pdf hex": "hex string",
    "flate stream": "stream",
    "base64": "base64",
    "base64 wrapped": "base64",
    "base64 of a package": "base64:member",
    "gzip": "gzip",
    "second member of a gzip": "gzip",
    "tar": "member 0:member 0",
    "tar in a gzip": "gzip:member 0",
    "member name of a tar": "gzip:member name",
    "package behind other bytes": "member 0",
    "png tEXt": "",
    "png zTXt": "zTXt",
    "png iTXt": "iTXt",
}


def quiet(texts: list[str], names: Any) -> bool:
    """Whether no message carries a form or a word of one; asked, never shown."""
    words = set(names.full) | set(names.short)
    return not any(word in words for text in texts for word in guard().words_of(text))


# -- the tree --------------------------------------------------------------------------------


def test_no_tracked_file_carries_the_name_outside_the_decided_lines() -> None:
    files = tree()
    report = guard().scan_files(files, guard().load_digests(), listed=True)
    packages = [name for name, _ in files if name.lower().endswith((".docx", ".xlsx", ".pdf"))]

    places = [f"{one.file}: {one.view}, {one.kind}, line {one.line}" for one in report.findings]

    assert places == []
    assert report.files > 100, "git listed almost nothing, so the guard would judge nothing"
    assert report.containers >= len(packages) > 0
    assert report.excused == len(guard().COPYRIGHT_FILES) == 11


# -- the digest file -------------------------------------------------------------------------


def test_the_digest_file_carries_every_form_and_no_text_of_one() -> None:
    digests = guard().load_digests()
    content = json.loads(DIGEST_FILE.read_text(encoding="utf-8"))

    assert sorted(digests.forms.values()) == sorted(COUNTED)
    assert set(content) == {"note", "salt", "forms", "word_prefixes"}
    assert guard().scan_files([("x", DIGEST_FILE.read_bytes())], digests).findings == []


def _without(key: str) -> Callable[[dict[str, Any]], object]:
    return lambda content: content.pop(key)


BROKEN: dict[str, tuple[Callable[[dict[str, Any]], object], str]] = {
    "no salt": (_without("salt"), "salt"),
    "short salt": (lambda content: content.update(salt="ab12"), "salt"),
    "upper case salt": (lambda content: content.update(salt="A" * 64), "salt"),
    "no prefixes": (lambda content: content.update(word_prefixes=[]), "prefix"),
    "odd prefix": (lambda content: content.update(word_prefixes=["zz"]), "prefix"),
    "no forms": (_without("forms"), "lacks the form"),
    "one form gone": (lambda content: content["forms"].pop(), "lacks the form"),
    "unknown kind": (lambda content: content["forms"][0].update(kind="else"), "kind"),
    "bad digest": (lambda content: content["forms"][0].update(digest="00"), "digest"),
}


@pytest.mark.parametrize("case", sorted(BROKEN))
def test_a_broken_digest_file_is_a_named_error_and_never_a_pass(case: str, tmp_path: Path) -> None:
    change, word = BROKEN[case]
    content = json.loads(DIGEST_FILE.read_text(encoding="utf-8"))
    change(content)
    target = tmp_path / "digests.json"
    target.write_text(json.dumps(content), encoding="utf-8")

    with pytest.raises(guard().DigestsMalformed, match=word):
        guard().load_digests(target)


def test_a_digest_file_that_is_missing_or_no_json_is_a_named_error(tmp_path: Path) -> None:
    broken = tmp_path / "digests.json"
    broken.write_text("{", encoding="utf-8")

    with pytest.raises(guard().DigestsMissing, match="not there"):
        guard().load_digests(tmp_path / "nothing.json")
    with pytest.raises(guard().DigestsMalformed, match="JSON"):
        guard().load_digests(broken)


# -- the decoys ------------------------------------------------------------------------------


@pytest.mark.parametrize("case", sorted(DECOYS))
def test_a_planted_form_is_found_in_every_encoding_and_every_container(case: str) -> None:
    build, kind = DECOYS[case]
    digests = decoy_digests()

    report = guard().scan_files([("planted", build())], digests)
    kinds = {one.kind for one in report.findings}
    views = [one.view for one in report.findings if one.kind == kind]

    assert kind in kinds
    # Bytes in front of a package stand in no member of it, and that is a finding of its own.
    assert ("unreadable" in kinds) == (case == "package behind other bytes")
    assert any(NEEDS_VIEW.get(case, "") in view for view in views)
    # The plain search of the comparison sees the same places through the same views.
    assert set(guard().plain_findings([("planted", build())], invented(), digests).findings) == set(report.findings)
    assert quiet([str(one) for one in report.findings], invented())


def test_a_file_without_a_form_gives_nothing_although_its_words_stand_there() -> None:
    apart = f"{INVENTED[0]} liegt vor dem Feld, {INVENTED[1]} dahinter. {INVENTED[0]}{INVENTED[1]}"
    longer = f"{INVENTED[0]}s {INVENTED[1]} und {INVENTED[0]} {INVENTED[1]}er"

    report = guard().scan_files([("a", apart.encode()), ("b", package({"c": longer.encode()}))], decoy_digests())

    assert report.findings == []
    assert (report.files, report.containers) == (2, 1)


def test_the_line_of_a_finding_is_the_line_of_the_file() -> None:
    report = guard().scan_files([("a", f"eins\nzwei\n{short_text()}\n".encode())], decoy_digests())

    assert [(one.view, one.line) for one in report.findings if one.view == "utf-8"] == [("utf-8", 3)]


UNOPENABLE: dict[str, tuple[str, Callable[[], bytes]]] = {
    "torn package": ("a.docx", lambda: package({"x": b"y" * 5000})[:60]),
    "no package at all": ("a.docx", lambda: b"kein Paket"),
    "empty pdf": ("a.pdf", lambda: b""),
    "pdf without an end": ("a.pdf", lambda: b"%PDF-1.7\n1 0 obj\n"),
    "encrypted pdf": ("a.pdf", lambda: pdf(b"<</Encrypt 5 0 R>>")),
    "broken flate stream": ("a.pdf", lambda: pdf(b"<</Filter/FlateDecode>>\nstream\nkein zlib\nendstream")),
    "torn gzip": ("a.gz", lambda: gzip.compress(b"y" * 5000)[:-12]),
    "gzip with more behind it": ("a", lambda: gzip.compress(b"nichts") + b"mehr"),
    "no gzip at all": ("a.tgz", lambda: b"kein Archiv"),
    "torn tar": ("a.tar", lambda: tarball({"a.txt": b"y" * 5000})[:900]),
    "bzip2": ("a", lambda: bz2.compress(b"nichts")),
    "xz": ("a", lambda: lzma.compress(b"nichts")),
    "7z by its suffix": ("a.7z", lambda: b"nichts"),
    "member outside the directory": ("a.docx", lambda: orphaned(b"y" * 200)),
    "bytes behind the end": ("a.docx", lambda: package({"a.txt": b"nichts"}) + zlib.compress(b"y" * 200)),
    "bytes in front": ("a", lambda: b"davor" + package({"a.txt": b"nichts"})),
    "package attached to a pdf": ("a.pdf", lambda: pdf(flate(package({"a.txt": b"nichts"})))),
    "torn png": ("a.png", lambda: png(b"tEXt", b"Author\x00abc")[:-9]),
}


@pytest.mark.parametrize("case", sorted(UNOPENABLE))
def test_a_container_that_does_not_open_is_a_finding_and_not_stepped_over(case: str) -> None:
    name, build = UNOPENABLE[case]

    report = guard().scan_files([(name, build())], decoy_digests())

    assert [(one.file, one.kind) for one in report.findings] == [(name, "unreadable")]


def test_a_path_that_carries_a_form_is_found_and_not_repeated() -> None:
    """The path is what a finding is named by, so here the finding names a number instead."""
    files = [("sauber.txt", b"x"), (f"docs/{short_text().replace(' ', '-')}.md", f"von {short_text()}".encode())]

    report = guard().scan_files(files, decoy_digests())

    assert ("tracked file 2", "path", "short", 1) in report.findings
    assert {one.file for one in report.findings} == {"tracked file 2"}
    assert quiet([str(one) for one in report.findings], invented())


def test_packages_nested_too_deeply_are_a_finding() -> None:
    blob = package({"a.txt": b"b"})
    for _ in range(6):
        blob = package({"a.zip": blob})

    report = guard().scan_files([("deep.zip", blob)], decoy_digests())

    assert [one.kind for one in report.findings] == ["unreadable"]


# -- the exception of C1 ---------------------------------------------------------------------


def copyright_line(holder: str) -> bytes:
    return f"/*\n * SPDX-FileCopyrightText: 2026 {holder}\n */\n".encode()


def judged(name: str, data: bytes) -> list[tuple[str, int]]:
    """Kind and line of what is left of one file after the exception, in the raw text."""
    found = guard().scan_files([(name, data)], decoy_digests()).findings
    return sorted({(one.kind, one.line) for one in found})


def test_the_exception_is_one_line_with_the_short_form_in_a_listed_file() -> None:
    listed = guard().COPYRIGHT_FILES[0]
    good = copyright_line(short_text())

    assert judged(listed, good) == []
    # Another file, the full form, a second mention, a second line, another holder: all red.
    assert judged("php/css/neu.css", good) == [("short", 2)]
    assert judged(listed, copyright_line(full_text())) == [("full", 2), ("no_copyright_line", 0), ("short", 2)]
    assert ("short", 4) in judged(listed, good + f"von {short_text()}".encode())
    assert ("no_copyright_line", 2) in judged(listed, good + good)
    assert ("no_copyright_line", 0) in judged(listed, copyright_line("jemand anderes"))
    twice = copyright_line(f"{short_text()} {short_text()}")
    assert ("short", 2) in judged(listed, twice)
    assert judged(listed, f"// Autor: {short_text()}\n".encode()) == [("no_copyright_line", 0), ("short", 1)]


def test_a_listed_file_that_is_gone_from_the_tree_is_named() -> None:
    listed = guard().COPYRIGHT_FILES
    files = [(name, copyright_line(short_text())) for name in listed[1:]]

    report = guard().scan_files(files, decoy_digests(), listed=True)

    assert [(one.file, one.kind) for one in report.findings] == [(listed[0], "no_copyright_line")]
    assert report.excused == len(listed) - 1


# -- the name itself -------------------------------------------------------------------------


def name_file(folder: Path, *lines: str) -> Path:
    target = folder / "name.txt"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def test_the_digests_belong_to_the_name_and_a_plain_search_agrees(tmp_path: Path) -> None:
    """The comparison only a machine with the name file can make; elsewhere it says so."""
    names = guard().names_from_environment()
    if names is None:
        return
    digests = guard().load_digests()
    files = tree()
    # The same places planted with the real name, in memory only.
    core = "".join(("<c><a>", " ".join(names.full), "</a></c>")).encode()
    planted = [
        ("text", " ".join(names.short).encode()),
        ("wide", " ".join(names.full).encode("utf-16-le")),
        ("package.docx", package({"docProps/core.xml": core})),
        ("page.pdf", pdf(flate(b"(" + " ".join(names.short).encode("latin-1", "replace") + b")"))),
    ]

    belongs = guard().digests_of(names, digests.salt) == digests
    in_tree = guard().scan_files(files, digests).findings, guard().plain_findings(files, names, digests).findings
    in_plants = [guard().scan_files([one], digests).findings for one in planted]
    plain_plants = [guard().plain_findings([one], names, digests).findings for one in planted]
    agree = set(in_tree[0]) == set(in_tree[1]) and [set(one) for one in in_plants] == [set(one) for one in plain_plants]
    hit = [bool(one) for one in in_plants]
    silent = quiet([DIGEST_FILE.read_text(encoding="utf-8"), *(str(one) for one in in_plants)], names)

    assert belongs
    assert agree
    assert hit == [True] * len(planted)
    assert silent


def test_no_name_file_is_a_named_refusal_and_no_silent_green() -> None:
    with pytest.warns(guard().OwnerNameRefusal, match=NAME_FILE_VAR):
        assert guard().names_from_environment({}) is None


@pytest.mark.parametrize("value", ["1", "yes", "0"])
def test_a_required_comparison_without_a_name_file_is_red(value: str) -> None:
    with pytest.raises(guard().NameRequired, match=REQUIRED_VAR):
        guard().names_from_environment({REQUIRED_VAR: value})


def test_a_name_file_in_the_tree_missing_or_malformed_is_a_named_error(tmp_path: Path) -> None:
    inside = {NAME_FILE_VAR: str(REPO_ROOT / "README.md")}
    absent = {NAME_FILE_VAR: str(tmp_path / "nothing.txt")}
    messages: list[str] = []
    for environment, error in ((inside, guard().NameFileInsideTree), (absent, guard().NameFileMissing)):
        with pytest.raises(error, match=NAME_FILE_VAR) as caught:
            guard().names_from_environment(environment)
        messages.append(str(caught.value))
    for lines in ((full_text(),), (full_text(), INVENTED[0]), (short_text(), full_text()), (full_text(), "a b", "c")):
        with pytest.raises(guard().NameFileMalformed, match=NAME_FILE_VAR) as caught:
            guard().names_from_environment({NAME_FILE_VAR: str(name_file(tmp_path, *lines))})
        messages.append(str(caught.value))

    assert quiet(messages, invented())


def test_a_name_in_memory_does_not_show_itself() -> None:
    assert quiet([repr(invented()), str(invented())], invented())


# -- the command line ------------------------------------------------------------------------


def run(*arguments: str, stdin: bytes = b"", **variables: str) -> tuple[int, str]:
    environment = {key: value for key, value in os.environ.items() if key not in (NAME_FILE_VAR, REQUIRED_VAR)}
    result = subprocess.run(  # noqa: S603 - this interpreter with fixed arguments
        [sys.executable, "-I", str(SCRIPT), *arguments],
        input=stdin,
        capture_output=True,
        check=False,
        env={**environment, "PYTHONIOENCODING": "utf-8", **variables},
        timeout=300,
    )
    return result.returncode, (result.stdout + result.stderr).decode("utf-8", "replace")


def test_the_command_line_writes_digests_out_of_a_name_file_and_shows_only_a_count(tmp_path: Path) -> None:
    out = tmp_path / "digests.json"
    named = name_file(tmp_path, full_text(), short_text())

    code, output = run("digests", "--out", str(out), PII_OWNER_NAME_FILE=str(named))
    written = guard().load_digests(out)

    assert (code, output.strip()) == (0, f"forms={len(COUNTED)}")
    assert guard().digests_of(invented(), written.salt) == written
    assert quiet([out.read_text(encoding="utf-8")], invented())


def test_the_command_line_refuses_digests_without_a_name_file_or_with_one_in_the_tree(tmp_path: Path) -> None:
    out = tmp_path / "digests.json"

    unset = run("digests", "--out", str(out))
    inside = run("digests", "--out", str(out), PII_OWNER_NAME_FILE=str(REPO_ROOT / "README.md"))

    assert (unset[0], inside[0]) == (2, 2)
    assert "NameRequired" in unset[1]
    assert "NameFileInsideTree" in inside[1]
    assert not out.exists()


def test_the_command_line_checks_standard_input_and_names_only_the_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In this process, with the decoy digests in place of the checked in ones."""
    module, digests = guard(), decoy_digests()
    monkeypatch.setattr(module, "load_digests", lambda: digests)
    monkeypatch.delenv(REQUIRED_VAR, raising=False)
    monkeypatch.setenv(NAME_FILE_VAR, str(name_file(tmp_path, full_text(), short_text())))

    codes = []
    for text in (f"eins\n{full_text()}\n", "nichts\n"):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode()), encoding="utf-8"))
        codes.append(module.main(["scan-stdin"]))
    output = capsys.readouterr().out

    assert codes == [1, 0]
    assert "<stdin>: view 'utf-8', full, line 2" in output
    assert "plain search agrees=yes" in output
    assert quiet([output], invented())


def test_the_command_line_says_loudly_that_it_could_not_compare() -> None:
    clean = run("scan-stdin", stdin=b"nichts\n")
    asked = run("scan-stdin", stdin=b"nichts\n", PII_OWNER_NAME_REQUIRED="1")

    assert clean[0] == 0
    assert "OwnerNameRefusal" in clean[1]
    assert "findings=0" in clean[1]
    assert asked[0] == 2
    assert "NameRequired" in asked[1]


def test_the_warning_of_the_guard_is_a_user_warning() -> None:
    """A category pytest shows in its report without being asked."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        guard().names_from_environment({})

    assert [issubclass(one.category, UserWarning) for one in caught] == [True]
