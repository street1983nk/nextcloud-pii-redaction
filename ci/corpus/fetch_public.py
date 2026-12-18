"""Public authority documents of the phase 4 test set, fetched at run time with fixed sizes and hashes.

usage: python3 ci/corpus/fetch_public.py [outdir]

What may be in the test set is decided by the licence, not by what happens to be
downloadable. ci/corpus/sources.json therefore names for every file a licence, a
legal basis, a personal data class and whether a changed version may be
distributed at all; without those thirteen fields nothing is fetched, and the
check runs before the first request. derivative_may_be_published says what the
licence really allows, decided per licence on its wording (owner decision
2026-12-18); the wording it rests on is quoted in the licences block of the
table, and where a doubt remains the flag stays false and the doubt is written
down. It is false where a changed version is really forbidden: every ND clause,
and a work whose only basis is section 5 subsection 2 UrhG, which orders the
prohibition of change of section 62 UrhG. For those files the changed version
stays out of the repository and out of every artifact (pitfall 6 of the phase
research). A flag that does not match its licence ends the run with exit 2.

Test corpora never go into the repository (CLAUDE.md). The default target is a
folder NEXT TO the repository, and a target inside the repository is refused, so
no run can drop a foreign document into the tree. Nothing here uploads anything.

Every host, redirects included, has to be https on port 443 and on the
allowlist. Checked on 2026-12-18 at the real fetch: all 29 URLs answer 200
without a single redirect. A download stops as soon as it grows past the fixed
size; it is written to <name>.tmp while it is hashed and moved into place only
when size and hash match. A file that is already there with the right hash is
kept and hashed again on every run. manifest.json lists what landed, with
licence, legal basis, personal data and the derivative flag per file, so the
later gates (plans 04-09, 04-16 and 04-17) read it instead of guessing.

Standard library only. A refusal or an error names the file and the reason on
stderr (of a URL only its host, never path or query), exit 2.
"""

import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, BinaryIO, Final

BLOCK: Final = 1024 * 1024
TIMEOUT_S: Final = 60
MANIFEST: Final = "manifest.json"
# Generic on purpose: names no project and no person.
USER_AGENT: Final = "Mozilla/5.0"

HERE: Final = Path(__file__).resolve().parent
SOURCES: Final = HERE / "sources.json"
REPO_ROOT: Final = HERE.parent.parent
# Next to the repository, never inside it (see the module text).
DEFAULT_OUTDIR: Final = REPO_ROOT.parent / "pii-corpus-public"

ALLOWED_HOSTS: Final = frozenset(
    {
        "www.rechtsprechung-im-internet.de",
        "transparenz.schleswig-holstein.de",
        "assets.publishing.service.gov.uk",
        "static.data.gouv.fr",
    }
)
# A redirect may stay within the domain of its source (checked 2026-12-18: none redirects at all).
ALLOWED_SUFFIXES: Final = (
    ".rechtsprechung-im-internet.de",
    ".schleswig-holstein.de",
    ".publishing.service.gov.uk",
    ".data.gouv.fr",
)

REQUIRED: Final = (
    "id",
    "url",
    "host",
    "bytes",
    "sha256",
    "format",
    "doctype",
    "language",
    "licence",
    "legal_basis",
    "personal_data",
    "derivative_may_be_published",
    "fetched",
)
DOCTYPES: Final = frozenset(
    {"bescheid", "ifg_antwort", "urteil", "ratsvorlage", "protokoll", "vermerk", "buergerbrief"}
)
LANGUAGES: Final = frozenset({"de", "en", "fr"})
PERSONAL_DATA: Final = frozenset({"none", "officials_only", "contains"})
ID = re.compile(r"[a-z0-9-]+")
FORMAT = re.compile(r"[a-z0-9]+")
SHA256 = re.compile(r"[0-9a-f]{64}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class Refused(Exception):
    """A field, a host, a size or a hash that is not allowed; str() is the reason, safe for a public log."""


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    url: str
    host: str
    bytes: int
    sha256: str
    format: str
    doctype: str
    language: str
    licence: str
    legal_basis: str
    personal_data: str
    derivative_may_be_published: bool
    fetched: str

    @property
    def name(self) -> str:
        return f"{self.id}.{self.format}"


def host_of(url: str) -> str:
    """Only the host of url, lowercased.

    Path and query can carry tokens of a login page a redirect points to, and
    stderr ends up in a public CI log, so a message never prints more than the host.
    """
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return "?"


def host_allowed(url: str) -> bool:
    """https, port 443, no user part, and a host of the allowlist or below one of its domains."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.username is not None or parts.password is not None:
        return False
    try:
        port = parts.port
    except ValueError:
        return False
    if port not in {None, 443}:
        return False
    host = (parts.hostname or "").lower()
    return host in ALLOWED_HOSTS or host.endswith(ALLOWED_SUFFIXES)


def _check_fields(entry: dict[str, Any]) -> None:
    """Every mandatory field is there; Refused names the one that is not."""
    for field in REQUIRED:
        if field not in entry:
            raise Refused(f"field {field} is missing")


def _check_values(entry: dict[str, Any]) -> None:
    """Every value is one the rules of plan 04-05 allow; Refused names the field."""
    checks: tuple[tuple[str, bool], ...] = (
        ("id", isinstance(entry["id"], str) and bool(ID.fullmatch(entry["id"]))),
        ("format", isinstance(entry["format"], str) and bool(FORMAT.fullmatch(entry["format"]))),
        ("bytes", isinstance(entry["bytes"], int) and not isinstance(entry["bytes"], bool) and entry["bytes"] > 0),
        ("sha256", isinstance(entry["sha256"], str) and bool(SHA256.fullmatch(entry["sha256"]))),
        ("doctype", entry["doctype"] in DOCTYPES),
        ("language", entry["language"] in LANGUAGES),
        ("personal_data", entry["personal_data"] in PERSONAL_DATA),
        ("legal_basis", isinstance(entry["legal_basis"], str) and len(entry["legal_basis"]) > 20),
        ("derivative_may_be_published", isinstance(entry["derivative_may_be_published"], bool)),
        ("fetched", isinstance(entry["fetched"], str) and bool(DATE.fullmatch(entry["fetched"]))),
        ("url", isinstance(entry["url"], str) and host_allowed(entry["url"])),
        ("host", entry["host"] == host_of(entry["url"]) if isinstance(entry["url"], str) else False),
    )
    for field, good in checks:
        if not good:
            raise Refused(f"field {field} of host {host_of(str(entry.get('url', '')))} is not allowed")


def load(path: Path) -> tuple[Document, ...]:
    """The table as documents, or Refused before anything is fetched."""
    table = json.loads(path.read_text(encoding="utf-8"))
    licences = table["licences"]
    documents: list[Document] = []
    seen: set[str] = set()
    for entry in table["documents"]:
        _check_fields(entry)
        _check_values(entry)
        if entry["licence"] not in licences:
            raise Refused(f"field licence names {entry['licence']}, which the table does not define")
        allowed = licences[entry["licence"]]["derivative_may_be_published"]
        if entry["derivative_may_be_published"] is not allowed:
            raise Refused(f"field derivative_may_be_published of {entry['id']} contradicts its licence")
        if entry["id"] in seen:
            raise Refused(f"field id {entry['id']} is there twice")
        seen.add(entry["id"])
        documents.append(Document(**{field: entry[field] for field in REQUIRED}))
    return tuple(documents)


class AllowlistRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to a URL host_allowed accepts."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        if not host_allowed(newurl):
            raise Refused(f"redirect to host {host_of(newurl)}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def default_opener() -> Any:
    return urllib.request.build_opener(AllowlistRedirects())


def request(document: Document) -> urllib.request.Request:
    # https only: every table URL and every redirect passes host_allowed before it is opened.
    return urllib.request.Request(document.url, headers={"User-Agent": USER_AGENT})  # noqa: S310


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(BLOCK):
            digest.update(block)
    return digest.hexdigest()


def copy_limited(source: BinaryIO, target: Path, limit: int) -> tuple[str, int]:
    """Copy and hash source into target; Refused as soon as more than limit bytes arrive."""
    digest = hashlib.sha256()
    size = 0
    with target.open("wb") as handle:
        while block := source.read(BLOCK):
            size += len(block)
            if size > limit:
                raise Refused(f"larger than {limit} bytes")
            digest.update(block)
            handle.write(block)
    return digest.hexdigest(), size


def cached(document: Document, outdir: Path) -> bool:
    target = outdir / document.name
    return target.is_file() and target.stat().st_size == document.bytes and sha256_of(target) == document.sha256


def fetch(document: Document, outdir: Path, opener: Any) -> None:
    """One file into place, or Refused with nothing of it left behind."""
    if cached(document, outdir):
        return
    if not host_allowed(document.url):
        raise Refused(f"host {host_of(document.url)}")
    target = outdir / document.name
    target.unlink(missing_ok=True)
    partial = target.with_name(target.name + ".tmp")
    try:
        with opener.open(request(document), timeout=TIMEOUT_S) as response:
            if not host_allowed(response.geturl()):
                raise Refused(f"final host {host_of(response.geturl())}")
            digest, size = copy_limited(response, partial, document.bytes)
        if size != document.bytes:
            raise Refused(f"size {size} of {document.bytes} bytes")
        if digest != document.sha256:
            raise Refused("checksum")
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def manifest(documents: tuple[Document, ...]) -> dict[str, object]:
    """What the later gates read: every file with its licence, legal basis, personal data and derivative flag."""
    return {"files": [{**asdict(document), "name": document.name} for document in documents]}


def write_manifest(outdir: Path, documents: tuple[Document, ...]) -> None:
    target = outdir / MANIFEST
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(json.dumps(manifest(documents), indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, target)


def outside_repository(outdir: Path) -> Path:
    """outdir, or Refused when it would put a foreign document into the tree."""
    resolved = outdir.resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise Refused("a target inside the repository is refused, test corpora never go into the repository")
    return resolved


def main(argv: list[str], opener: Any = None) -> int:
    if len(argv) > 1:
        sys.stderr.write("usage: python3 ci/corpus/fetch_public.py [outdir]\n")
        return 2
    opener = opener if opener is not None else default_opener()
    current = "sources.json"  # what a message names: the file being worked on
    try:
        outdir = outside_repository(Path(argv[0]) if argv else DEFAULT_OUTDIR)
        documents = load(SOURCES)
        outdir.mkdir(parents=True, exist_ok=True)
        for document in documents:
            current = document.name
            fetch(document, outdir, opener)
        current = MANIFEST
        write_manifest(outdir, documents)
    except Refused as refusal:
        sys.stderr.write(f"{current} was refused ({refusal})\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"{current} could not be fetched ({type(error).__name__})\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
