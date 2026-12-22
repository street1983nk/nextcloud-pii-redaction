"""Every manifest fragment of the leak zoo against the closed class table (plan 04-02).

usage: python3 ci/zoo/check_manifest.py <zoodir> [--strict] [--files <dir>]

The producer plans never write a common manifest: each of them writes its own
fragment (manifest.stage_a.json for plan 04-10, manifest.stage_b.json for 04-11,
manifest.mrc.json for 04-14, manifest.acrobat.json for 04-15 and for the two
classes of 04-13, which owner decision D-04-02 moved from JSignPdf to the Acrobat
hand round), so two plans of one wave never write the same file at the same
time. This script is the only place that
puts the fragments back together and holds them against classes.json.

Without --strict it checks form and consistency only: every entry knows its
class, no key stands in two fragments, the markers and the proof channels are
the ones the table gives, no marker stands in a file name, a file of stage B is
there and its size and sha256 are the ones after the checkout. An empty set of
fragments is valid then, because the producer plans run later than this one.

With --strict it also demands completeness: all 29 entries of the table, that is
the 26 class keys of the 22 leak classes plus the 3 counterparts. It counts
entries, not classes: a class with two keys (Z17) or four (Z18) is covered only
when every one of its keys has an entry, and a missing counterpart is the same
fault as a missing class, because without it no counter check is possible
(T-04-05). The strict mode runs in the phase gate (plan 04-21) and until then it
names the open entries one by one on stderr instead of tolerating a gap.

An open entry may be a NAMED one. ci/zoo/open_findings.json lists the classes whose
table entry promises a slot to a channel that cannot find it in a real file; such a
class is open until the owner has decided about the table, and the strict run says
which channel and which slots hold it open instead of a bare "has no entry". This
script proves nothing itself and stays standard library only, so it can run on a
runner without the reading libraries: that every channel of an entry finds every
slot it names is held by the builders and by the tests, and what this script adds
is the contradiction nobody else would see: a class that carries an entry AND an
open finding is a finding here, because one of the two is wrong.

Stage A knows no hash: those files are rebuilt in every run and byte equality is
expressly not asked for (pattern 2 of the research). They carry sha256 null,
bytes null and rebuilt_each_run true, and a hash on such an entry is a fault as
surely as a missing hash on stage B.

Standard library only. One line per finding on stderr, the number of checked
entries on stdout, exit 2 for a finding, exit 1 for an incomplete strict run.
No finding ever carries a marker: a message names the key, the slot or the file
name and nothing else (T-04-04), because the log of a public repository is
readable for everyone.
"""

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

CLASSES: Final = "classes.json"
FRAGMENTS: Final = "manifest.*.json"
FINDINGS: Final = "open_findings.json"
FINDING_FIELDS: Final = frozenset({"key", "channel", "slots", "measured", "measured_on", "reason", "proposal"})
FINDINGS_FIELDS: Final = frozenset({"note", "entries"})
BLOCK: Final = 1024 * 1024
ENTRY_FIELDS: Final = frozenset(
    {"key", "file", "sha256", "bytes", "markers", "proof", "origin", "licence", "personal_data", "normalise"}
)
STAGE_A_FIELDS: Final = frozenset({"rebuilt_each_run"})
ORIGIN_FIELDS: Final = frozenset({"stage", "tool", "version", "os", "built", "recipe"})
FRAGMENT_FIELDS: Final = frozenset({"entries"})
FRAGMENT_EXTRA: Final = frozenset({"note"})
FILE_ROOT: Final = "files/"
BUILT: Final = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}")
SHA256: Final = re.compile(r"^[0-9a-f]{64}$")


class Refused(Exception):
    """A fragment or the table itself cannot be read at all."""


def load(path: Path) -> Any:
    """One JSON file, or a refusal that names the file and the reason, never its content."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise Refused(f"{path.name} cannot be read ({type(error).__name__})") from error
    except ValueError as error:
        raise Refused(f"{path.name} is no JSON ({type(error).__name__})") from error


def table(zoo: Path) -> dict[str, dict[str, Any]]:
    """The class table by key; a missing or broken table is a refusal, never an assumption."""
    content = load(zoo / CLASSES)
    if not isinstance(content, dict) or not isinstance(content.get("entries"), list):
        raise Refused(f"{CLASSES} carries no list of entries")
    entries: dict[str, dict[str, Any]] = {}
    for item in content["entries"]:
        if not isinstance(item, dict) or not isinstance(item.get("key"), str):
            raise Refused(f"{CLASSES} carries an entry without a key")
        if item["key"] in entries:
            raise Refused(f"{CLASSES} carries the key {item['key']} twice")
        entries[item["key"]] = item
    if not entries:
        raise Refused(f"{CLASSES} is empty")
    return entries


def digest_and_size(path: Path) -> tuple[str, int]:
    """The sha256 and the size of a file as it stands after the checkout."""
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        while block := source.read(BLOCK):
            sha.update(block)
            size += len(block)
    return sha.hexdigest(), size


def field_findings(key: str, record: dict[str, Any], stage: str) -> list[str]:
    """The shape of one entry: nothing missing, nothing the contract does not know."""
    findings = []
    allowed = ENTRY_FIELDS | (STAGE_A_FIELDS if stage == "A" else frozenset())
    for name in sorted(ENTRY_FIELDS - set(record)):
        findings.append(f"{key}: the field {name} is missing")
    for name in sorted(set(record) - allowed):
        findings.append(f"{key}: the field {name} is unknown to the contract")
    if stage == "A" and record.get("rebuilt_each_run") is not True:
        findings.append(f"{key}: stage A needs rebuilt_each_run true")
    origin = record.get("origin")
    if not isinstance(origin, dict):
        findings.append(f"{key}: the field origin is no table")
        return findings
    for name in sorted(ORIGIN_FIELDS - set(origin)):
        findings.append(f"{key}: origin.{name} is missing")
    for name in sorted(set(origin) - ORIGIN_FIELDS):
        findings.append(f"{key}: origin.{name} is unknown to the contract")
    for name in sorted(ORIGIN_FIELDS & set(origin)):
        if not isinstance(origin[name], str) or not origin[name].strip():
            findings.append(f"{key}: origin.{name} carries no value")
    if isinstance(origin.get("built"), str) and not BUILT.match(origin["built"]):
        findings.append(f"{key}: origin.built is no date")
    for name in ("licence", "personal_data"):
        value = record.get(name)
        if not isinstance(value, str) or not value.strip():
            findings.append(f"{key}: the field {name} carries no value")
    personal = record.get("personal_data")
    if isinstance(personal, str) and personal.strip() and not personal.startswith("none"):
        findings.append(f"{key}: personal_data says '{personal}', a zoo file carries no real person")
    return findings


def contract_findings(key: str, record: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    """What the entry says about its class against what the table says."""
    findings = []
    markers = record.get("markers")
    if not isinstance(markers, dict):
        findings.append(f"{key}: the field markers is no table")
    else:
        for slot in sorted(set(expected["markers"]) - set(markers)):
            findings.append(f"{key}: the slot {slot} of the class table has no marker in the fragment")
        for slot in sorted(set(markers) - set(expected["markers"])):
            findings.append(f"{key}: the slot {slot} is unknown to the class table")
        for slot in sorted(set(markers) & set(expected["markers"])):
            if markers[slot] != expected["markers"][slot]:
                findings.append(f"{key}: the marker of the slot {slot} is not the one of the class table")
    if record.get("proof") != expected["proof"]:
        kinds = [channel.get("kind") for channel in record["proof"]] if isinstance(record.get("proof"), list) else []
        findings.append(f"{key}: the proof channels {kinds} are not the ones of the class table")
    if record.get("normalise") != expected["normalise"]:
        findings.append(f"{key}: normalise {record.get('normalise')} contradicts the class table")
    origin = record.get("origin")
    if isinstance(origin, dict):
        if origin.get("stage") != expected["stage"]:
            findings.append(f"{key}: origin.stage {origin.get('stage')} contradicts the class table")
        if origin.get("tool") != expected["tool"]:
            findings.append(f"{key}: origin.tool '{origin.get('tool')}' contradicts the class table")
    return findings


def file_findings(key: str, record: dict[str, Any], expected: dict[str, Any], files: Path) -> list[str]:
    """The file of an entry: where it may stand, whether it is there, and whether it is the one."""
    findings = []
    name = record.get("file")
    if not isinstance(name, str) or not name:
        return [f"{key}: the field file carries no path"]
    if not name.startswith(FILE_ROOT) or ".." in Path(name).parts or Path(name).is_absolute():
        findings.append(f"{key}: the path {name} does not stand under {FILE_ROOT}")
    if not name.endswith("." + str(expected["format"])):
        findings.append(f"{key}: the path {name} does not carry the format {expected['format']}")
    stage = str(expected["stage"])
    stated_hash, stated_size = record.get("sha256"), record.get("bytes")
    if stage == "A":
        if stated_hash is not None or stated_size is not None:
            findings.append(f"{key}: stage A is rebuilt in every run and carries sha256 null and bytes null")
    else:
        if not isinstance(stated_hash, str) or not SHA256.match(stated_hash):
            findings.append(f"{key}: stage {stage} needs a sha256")
        if not isinstance(stated_size, int) or stated_size <= 0:
            findings.append(f"{key}: stage {stage} needs a size in bytes")
    path = files / name
    if not path.is_file():
        if stage != "A":
            findings.append(f"{key}: the file {name} is missing")
        return findings
    if not isinstance(stated_hash, str) or not isinstance(stated_size, int):
        return findings
    found_hash, found_size = digest_and_size(path)
    if found_size != stated_size:
        findings.append(f"{key}: the file {name} has {found_size} bytes, the fragment says {stated_size}")
    if found_hash != stated_hash:
        findings.append(f"{key}: the file {name} has another sha256 than the fragment says")
    return findings


def channel_label(channel: dict[str, Any]) -> str:
    """The name of one channel of an entry, spelled as ci/zoo/proof.py spells it (a test holds both equal)."""
    label = str(channel.get("kind"))
    if "revision" in channel:
        label += f":{channel['revision']}"
    if "dpi" in channel:
        label += f"@{channel['dpi']}"
    return label


def open_findings(zoo: Path, expected: dict[str, dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """The named open findings by key, and what is wrong with the list itself.

    The list is optional: a zoo without it has no named finding. Where it is there it has
    to name a class of the table, a channel that class really has, and slots that channel
    really promises, because a finding about a channel nobody asks is no finding at all.
    """
    path = zoo / FINDINGS
    if not path.is_file():
        return {}, []
    content = load(path)
    if not isinstance(content, dict) or not isinstance(content.get("entries"), list):
        return {}, [f"{FINDINGS}: carries no list of entries"]
    problems = [
        f"{FINDINGS}: the field {name} is unknown to the contract" for name in sorted(set(content) - FINDINGS_FIELDS)
    ]
    named: dict[str, dict[str, Any]] = {}
    for item in content["entries"]:
        if not isinstance(item, dict) or not isinstance(item.get("key"), str):
            problems.append(f"{FINDINGS}: carries an entry without a key")
            continue
        key = item["key"]
        if key not in expected:
            problems.append(f"{FINDINGS}: the key {key} is not in the class table")
            continue
        if key in named:
            problems.append(f"{FINDINGS}: the key {key} stands twice")
            continue
        named[key] = item
        for name in sorted(FINDING_FIELDS - set(item)):
            problems.append(f"{FINDINGS}: {key} misses the field {name}")
        for name in sorted(set(item) - FINDING_FIELDS):
            problems.append(f"{FINDINGS}: {key} carries the unknown field {name}")
        for name in ("measured", "measured_on", "reason", "proposal"):
            if name in item and (not isinstance(item[name], str) or not item[name].strip()):
                problems.append(f"{FINDINGS}: {key} carries no value for {name}")
        if isinstance(item.get("measured"), str) and not BUILT.match(item["measured"]):
            problems.append(f"{FINDINGS}: {key} names no date for measured")
        promised = {channel_label(channel): channel.get("slots") or [] for channel in expected[key]["proof"]}
        if item.get("channel") not in promised:
            problems.append(f"{FINDINGS}: {key} names a channel its class does not have")
            continue
        slots = item.get("slots")
        if (
            not isinstance(slots, list)
            or not slots
            or [slot for slot in slots if slot not in promised[item["channel"]]]
        ):
            problems.append(f"{FINDINGS}: {key} names slots the channel {item['channel']} does not promise")
    return named, problems


def marker_findings(key: str, record: dict[str, Any], markers: set[str], seen: dict[str, str]) -> list[str]:
    """A marker never stands in a file name and never twice in the zoo."""
    findings = []
    name = record.get("file")
    if isinstance(name, str) and [one for one in markers if one in name]:
        findings.append(f"{key}: the file name carries a marker, which a directory listing would publish")
    own = record.get("markers")
    if not isinstance(own, dict):
        return findings
    for slot, value in own.items():
        if not isinstance(value, str):
            findings.append(f"{key}: the marker of the slot {slot} is no text")
            continue
        if value in seen and seen[value] != key:
            findings.append(f"{key}: the marker of the slot {slot} already belongs to {seen[value]}")
        seen[value] = key
    return findings


def check(zoo: Path, files: Path, strict: bool, report: Any) -> tuple[int, int, int]:
    """Every fragment against the table; (findings, checked entries, open entries)."""
    expected = table(zoo)
    markers = {value for item in expected.values() for value in item["markers"].values()}
    named, findings = open_findings(zoo, expected)
    where: dict[str, str] = {}
    seen: dict[str, str] = {}
    for fragment in sorted(zoo.glob(FRAGMENTS)):
        content = load(fragment)
        if not isinstance(content, dict) or not isinstance(content.get("entries"), list):
            findings.append(f"{fragment.name}: carries no list of entries")
            continue
        for name in sorted(set(content) - FRAGMENT_FIELDS - FRAGMENT_EXTRA):
            findings.append(f"{fragment.name}: the field {name} is unknown to the contract")
        for record in content["entries"]:
            if not isinstance(record, dict) or not isinstance(record.get("key"), str):
                findings.append(f"{fragment.name}: carries an entry without a key")
                continue
            key = record["key"]
            if key not in expected:
                findings.append(f"{fragment.name}: the key {key} is not in the class table")
                continue
            if key in where:
                findings.append(f"{key} stands in {fragment.name} and already in {where[key]}")
                continue
            where[key] = fragment.name
            findings.extend(field_findings(key, record, str(expected[key]["stage"])))
            findings.extend(contract_findings(key, record, expected[key]))
            findings.extend(file_findings(key, record, expected[key], files))
            findings.extend(marker_findings(key, record, markers, seen))
    for key in sorted(set(named) & set(where)):
        findings.append(
            f"{key} carries an entry in {where[key]} and an open finding in {FINDINGS}: one of them is wrong"
        )
    for line in findings:
        report.write(line + "\n")
    missing = [key for key in expected if key not in where]
    if strict and missing:
        for key in missing:
            item = expected[key]
            name = item["class"] if item["class"] else "counterpart"
            why = ""
            if key in named:
                slots = ",".join(str(slot) for slot in named[key].get("slots") or [])
                why = f": open finding, the channel {named[key].get('channel')} does not find {slots}"
            report.write(f"open: {key} ({name}, stage {item['stage']}, plan {item['plan']}) has no entry{why}\n")
    return len(findings), len(where), len(missing)


def main(argv: list[str]) -> int:
    strict = "--strict" in argv
    rest = [one for one in argv if one != "--strict"]
    files: Path | None = None
    if "--files" in rest:
        at = rest.index("--files")
        if at + 1 >= len(rest):
            sys.stderr.write("usage: python3 ci/zoo/check_manifest.py <zoodir> [--strict] [--files <dir>]\n")
            return 2
        files = Path(rest[at + 1])
        rest = rest[:at] + rest[at + 2 :]
    if len(rest) != 1:
        sys.stderr.write("usage: python3 ci/zoo/check_manifest.py <zoodir> [--strict] [--files <dir>]\n")
        return 2
    zoo = Path(rest[0])
    try:
        found, checked, missing = check(zoo, files if files is not None else zoo, strict, sys.stderr)
    except Refused as refusal:
        sys.stderr.write(f"{refusal}\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"the zoo in {zoo.name} cannot be read ({type(error).__name__})\n")
        return 2
    mode = "ja" if strict else "nein"
    sys.stdout.write(f"ZOO-MANIFEST entries={checked} findings={found} open={missing} strict={mode}\n")
    if found:
        return 2
    if strict and missing:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
