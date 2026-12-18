"""ci/corpus/fetch_public.py and ci/corpus/sources.json: the source table and the fetch, without the network.

The table decides what the test set of phase 4 may take its real structure from.
Every entry has to name licence, legal basis and personal data, and nothing is
fetched before those fields are there; the wording of every licence is quoted in
04-05-SUMMARY.md. The fetch itself is the pattern of ci/fetch_corpus.py: host
allowlist, fixed size, fixed sha256, tmp plus os.replace, never into the tree.
"""

import functools
import hashlib
import importlib.util
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT

SOURCES = REPO_ROOT / "ci" / "corpus" / "sources.json"
SCRIPT = REPO_ROOT / "ci" / "corpus" / "fetch_public.py"
DOCTYPES = frozenset({"bescheid", "ifg_antwort", "urteil", "ratsvorlage", "protokoll", "vermerk", "buergerbrief"})
LANGUAGES = frozenset({"de", "en", "fr"})
PERSONAL_DATA = frozenset({"none", "officials_only", "contains"})
# Written out here on purpose: the test holds the field list of plan 04-05, not the one of the script.
MANDATORY = (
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


@functools.cache
def fp() -> ModuleType:
    """ci/corpus/fetch_public.py as a module, loaded once (conftest.ci_module only knows ci/<name>.py)."""
    spec = importlib.util.spec_from_file_location("ci_corpus_fetch_public", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table() -> dict[str, Any]:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


def documents() -> tuple[Any, ...]:
    return fp().load(SOURCES)


class Response(io.BytesIO):
    """A download; counts how many bytes the reader took."""

    def __init__(self, data: bytes, url: str) -> None:
        super().__init__(data)
        self.url = url
        self.taken = 0

    def geturl(self) -> str:
        return self.url

    def read(self, size: int | None = -1) -> bytes:
        block = super().read(size)
        self.taken += len(block)
        return block


class FakeOpener:
    """Answers every URL with the bytes in files; remembers the requests."""

    def __init__(self, files: dict[str, bytes], final_url: dict[str, str] | None = None) -> None:
        self.files = files
        self.final_url = final_url or {}
        self.asked: list[urllib.request.Request] = []
        self.responses: list[Response] = []

    def open(self, req: urllib.request.Request, timeout: float) -> Response:
        assert timeout > 0
        self.asked.append(req)
        url = req.get_full_url()
        response = Response(self.files[url], self.final_url.get(url, url))
        self.responses.append(response)
        return response


class BrokenOpener:
    def open(self, _req: object, timeout: float) -> Response:
        assert timeout > 0
        raise OSError("no route")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _entry(name: str, data: bytes, host: str = "assets.publishing.service.gov.uk", **extra: Any) -> dict[str, Any]:
    entry = {
        "id": name,
        "url": f"https://{host}/media/{name}.pdf",
        "host": host,
        "bytes": len(data),
        "sha256": _sha(data),
        "format": "pdf",
        "doctype": "protokoll",
        "language": "en",
        "licence": "CC-BY-4.0",
        "legal_basis": "test basis, long enough to be a real sentence",
        "personal_data": "none",
        "derivative_may_be_published": True,
        "fetched": "2026-12-18",
    }
    entry.update(extra)
    return entry


def _table_file(tmp_path: Path, *entries: dict[str, Any]) -> Path:
    target = tmp_path / "sources.json"
    target.write_text(
        json.dumps(
            {
                "licences": {
                    "CC-BY-4.0": {
                        "title": "t",
                        "url": "u",
                        "derivative_may_be_published": True,
                        "derivative_basis": "b",
                    },
                    "CC-BY-ND-4.0": {
                        "title": "t",
                        "url": "u",
                        "derivative_may_be_published": False,
                        "derivative_basis": "b",
                    },
                },
                "documents": list(entries),
            }
        ),
        encoding="utf-8",
    )
    return target


# -- the table ---------------------------------------------------------------------------


def test_the_table_holds_at_least_25_documents_over_all_doctypes_and_languages() -> None:
    docs = documents()
    assert len(docs) >= 25
    assert {doc.doctype for doc in docs} == DOCTYPES
    assert {doc.language for doc in docs} == LANGUAGES


def test_every_document_names_licence_legal_basis_and_personal_data() -> None:
    for doc in documents():
        assert doc.licence, doc.id
        assert len(doc.legal_basis) > 20, doc.id
        assert doc.personal_data in PERSONAL_DATA, doc.id
        assert isinstance(doc.derivative_may_be_published, bool), doc.id
        assert re.fullmatch(r"[0-9a-f]{64}", doc.sha256), doc.id
        assert doc.bytes > 0, doc.id
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", doc.fetched), doc.id


def test_the_evidence_of_every_field_is_in_the_table_not_guessed() -> None:
    entries = {entry["id"]: entry for entry in table()["documents"]}
    for doc in documents():
        evidence = entries[doc.id]["personal_data_evidence"]
        assert "2026-12-18" in evidence, doc.id
        assert len(evidence) > 40, doc.id


def test_the_derivative_flag_follows_the_licence_and_both_kinds_are_in_the_table() -> None:
    licences = table()["licences"]
    for doc in documents():
        assert doc.derivative_may_be_published == licences[doc.licence]["derivative_may_be_published"], doc.id
    flags = {doc.derivative_may_be_published for doc in documents()}
    assert flags == {True, False}, "the table has to tell both kinds apart before a derivative exists"


def test_positive_control_the_flag_of_every_licence_matches_the_wording_of_that_licence() -> None:
    """Owner decision 18.12.2026: the field says what the licence really allows, per licence, on its wording.

    The expectation is written out here, from the wording that was read on
    18.12.2026, so the test holds the licences and not the table against itself:
    section 5 subsection 1 UrhG ("geniessen keinen urheberrechtlichen Schutz",
    and unlike subsection 2 no reference to section 62), CC BY 4.0 ("produce,
    reproduce, and Share Adapted Material"), OGL v3.0 ("adapt the Information")
    and Licence Ouverte 1.0 and 2.0 ("adapter, modifier ... creer des
    Informations derivees") allow a changed version; CC BY-ND 4.0 forbids it
    ("produce and reproduce, but not Share, Adapted Material").
    """
    expected = {
        "official-work-de": True,
        "CC-BY-4.0": True,
        "OGL-UK-3.0": True,
        "etalab-2.0": True,
        "etalab-1.0": True,
        "CC-BY-ND-4.0": False,
    }
    licences = table()["licences"]
    assert set(licences) == set(expected), "a new licence needs its own reading of the wording"
    for name, allowed in expected.items():
        assert licences[name]["derivative_may_be_published"] is allowed, name


@pytest.mark.parametrize(
    ("licence", "quote"),
    [
        ("official-work-de", "geniessen keinen urheberrechtlichen Schutz"),
        ("official-work-de", "Paragraf 62 Abs. 1 bis 3"),
        ("CC-BY-4.0", "produce, reproduce, and Share Adapted Material"),
        ("CC-BY-ND-4.0", "produce and reproduce, but not Share, Adapted Material"),
        ("OGL-UK-3.0", "adapt the Information"),
        ("etalab-2.0", "Informations derivees"),
        ("etalab-1.0", "Informations derivees"),
    ],
)
def test_every_licence_quotes_the_place_its_flag_rests_on(licence: str, quote: str) -> None:
    basis = table()["licences"][licence]["derivative_basis"]
    assert quote in basis, licence
    assert "2026-12-18" in basis, licence


def test_an_nd_clause_is_never_publishable_as_a_derivative() -> None:
    """What stays false is what the licence really forbids, and that is every ND clause."""
    nd = [doc for doc in documents() if doc.licence.endswith("ND-4.0")]
    assert nd, "the table has to keep documents with an ND clause, they are the hard case"
    for doc in nd:
        assert doc.derivative_may_be_published is False, doc.id


def test_a_flag_that_is_true_in_spite_of_section_5_subsection_2_carries_the_reason_in_the_table() -> None:
    """Only a licence of the publisher itself can lift the prohibition of change; the reason has to be written down."""
    for entry in table()["documents"]:
        # The phrase of a basis that really claims subsection 2, not the one that rules it out for subsection 1.
        claims_subsection_2 = "section 5 subsection 2 urhg" in entry["legal_basis"].lower()
        if claims_subsection_2 and entry["derivative_may_be_published"]:
            assert len(entry.get("derivative_note", "")) > 40, entry["id"]


def test_counter_check_a_source_with_cc_by_nd_turned_to_true_ends_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real table, with one real ND document flipped to true: the run has to refuse it before any request."""
    module = fp()
    changed = table()
    flipped = next(entry for entry in changed["documents"] if entry["licence"] == "CC-BY-ND-4.0")
    flipped["derivative_may_be_published"] = True
    target = tmp_path / "sources.json"
    target.write_text(json.dumps(changed), encoding="utf-8")
    monkeypatch.setattr(module, "SOURCES", target)
    opener = FakeOpener({})

    assert module.main([str(tmp_path / "out")], opener) == 2

    assert opener.asked == []
    err = capsys.readouterr().err
    assert "derivative_may_be_published" in err
    assert flipped["id"] in err


def test_every_identity_is_unique_and_safe_as_a_file_name() -> None:
    docs = documents()
    assert len({doc.id for doc in docs}) == len(docs)
    assert len({doc.sha256 for doc in docs}) == len(docs)
    assert len({doc.url for doc in docs}) == len(docs)
    for doc in docs:
        assert re.fullmatch(r"[a-z0-9-]+", doc.id), doc.id
        assert re.fullmatch(r"[a-z0-9]+", doc.format), doc.id
        assert doc.name == f"{doc.id}.{doc.format}"


def test_every_url_is_allowed_and_its_host_field_is_the_host_of_the_url() -> None:
    module = fp()
    for doc in documents():
        assert module.host_allowed(doc.url), doc.id
        assert urllib.parse.urlsplit(doc.url).hostname == doc.host, doc.id
        assert doc.host in module.ALLOWED_HOSTS or doc.host.endswith(module.ALLOWED_SUFFIXES), doc.id


def test_a_rejected_source_is_written_down_with_its_reason() -> None:
    rejected = table()["rejected_sources"]
    assert len(rejected) >= 2
    hosts = {entry["host"] for entry in rejected}
    assert any("rechtsinformationen.bund.de" in host for host in hosts), "open question 7 has to be answered here"
    for entry in rejected:
        assert len(entry["reason"]) > 40, entry["host"]


def test_the_table_and_the_script_are_ascii_and_the_files_never_enter_the_repository() -> None:
    for path in (SOURCES, SCRIPT):
        text = path.read_text(encoding="utf-8")
        assert text.isascii(), path.name
    outdir = fp().DEFAULT_OUTDIR.resolve()
    assert outdir != REPO_ROOT.resolve()
    assert REPO_ROOT.resolve() not in outdir.parents
    assert not list((REPO_ROOT / "ci" / "corpus").glob("*.pdf"))
    assert not list((REPO_ROOT / "ci" / "corpus").glob("*.zip"))


# -- nothing is fetched before the table is complete --------------------------------------


def test_the_script_demands_exactly_the_mandatory_fields_of_the_plan() -> None:
    assert tuple(fp().REQUIRED) == MANDATORY


@pytest.mark.parametrize("missing", MANDATORY)
def test_an_entry_without_a_mandatory_field_stops_the_run_before_any_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], missing: str
) -> None:
    module = fp()
    entry = _entry("a", b"bytes")
    del entry[missing]
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    opener = FakeOpener({})

    assert module.main([str(tmp_path / "out")], opener) == 2

    assert opener.asked == []
    assert missing in capsys.readouterr().err


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("doctype", "rechnung"),
        ("language", "it"),
        ("personal_data", "maybe"),
        ("licence", "WTFPL"),
        ("sha256", "nothex"),
        ("bytes", 0),
        ("derivative_may_be_published", "yes"),
        ("fetched", "yesterday"),
        ("id", "../escape"),
        ("legal_basis", ""),
    ],
)
def test_a_field_with_a_value_outside_the_rules_stops_the_run_before_any_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: Any
) -> None:
    module = fp()
    entry = _entry("a", b"bytes", **{field: value})
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    opener = FakeOpener({})
    assert module.main([str(tmp_path / "out")], opener) == 2
    assert opener.asked == []


def test_a_derivative_flag_that_contradicts_the_licence_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    entry = _entry("a", b"bytes", licence="CC-BY-ND-4.0", derivative_may_be_published=True)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    opener = FakeOpener({})
    assert module.main([str(tmp_path / "out")], opener) == 2
    assert opener.asked == []


def test_a_host_field_that_does_not_match_the_url_stops_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    entry = _entry("a", b"bytes", host="www.gov.uk")
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    opener = FakeOpener({})
    assert module.main([str(tmp_path / "out")], opener) == 2
    assert opener.asked == []


def test_two_entries_with_the_same_identity_stop_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = fp()
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, _entry("a", b"one"), _entry("a", b"two")))
    opener = FakeOpener({})
    assert module.main([str(tmp_path / "out")], opener) == 2
    assert opener.asked == []


# -- the host allowlist -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "allowed"),
    [
        ("https://www.rechtsprechung-im-internet.de/jportal/docs/bsjrs/jb-X.zip", True),
        ("https://transparenz.schleswig-holstein.de/dataset/x/download/y.pdf", True),
        ("https://assets.publishing.service.gov.uk/media/x/y.pdf", True),
        ("https://static.data.gouv.fr/resources/x/y.pdf", True),
        ("https://static.data.gouv.fr:443/resources/x/y.pdf", True),
        ("http://www.rechtsprechung-im-internet.de/x.zip", False),
        ("https://www.rechtsprechung-im-internet.de:8443/x.zip", False),
        ("https://www.rechtsprechung-im-internet.de:notaport/x.zip", False),
        ("https://user@static.data.gouv.fr/x.pdf", False),
        ("https://user:pw@static.data.gouv.fr/x.pdf", False),
        ("https://static.data.gouv.fr.evil.example/x.pdf", False),
        # A real subdomain of data.gouv.fr, so the suffix rule lets it through on purpose.
        ("https://evilstatic.data.gouv.fr/x.pdf", True),
        ("https://data.gouv.fr.evil.example/x.pdf", False),
        ("https://xdata.gouv.fr/x.pdf", False),
        ("https://www.gov.uk/x.pdf", False),
        ("https://eur-lex.europa.eu/x.pdf", False),
        ("https://testphase.rechtsinformationen.bund.de/x.pdf", False),
        ("https://dserver.bundestag.de/btd/19/135/1913500.pdf", False),
        ("ftp://static.data.gouv.fr/x.pdf", False),
        ("", False),
    ],
)
def test_the_host_allowlist(url: str, allowed: bool) -> None:
    assert fp().host_allowed(url) is allowed


def test_a_table_url_outside_the_allowlist_is_never_asked_and_only_its_host_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = fp()
    entry = _entry("a", b"bytes", host="evil.example")
    entry["url"] = "https://evil.example/secret/path?token=abc"
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    opener = FakeOpener({})
    assert module.main([str(tmp_path / "out")], opener) == 2
    err = capsys.readouterr().err
    assert "evil.example" in err
    assert "secret" not in err
    assert "token" not in err
    assert opener.asked == []


def test_a_redirect_to_a_foreign_host_is_refused_even_after_an_allowed_first_target() -> None:
    handler = fp().AllowlistRedirects()
    req = urllib.request.Request("https://static.data.gouv.fr/resources/x/y.pdf")
    with pytest.raises(fp().Refused, match=r"redirect to host evil\.example$"):
        handler.redirect_request(req, None, 302, "Found", {}, "https://evil.example/login?next=x")
    with pytest.raises(fp().Refused):
        handler.redirect_request(req, None, 301, "Moved", {}, "http://static.data.gouv.fr/resources/x/y.pdf")


def test_control_a_redirect_on_an_allowed_host_is_followed_with_the_user_agent() -> None:
    handler = fp().AllowlistRedirects()
    doc = documents()[0]
    target = "https://www.rechtsprechung-im-internet.de/jportal/docs/bsjrs/other.zip"
    followed = handler.redirect_request(fp().request(doc), None, 301, "Moved", {}, target)
    assert followed.get_full_url() == target
    assert followed.get_header("User-agent") == fp().USER_AGENT


def test_the_user_agent_names_no_project_and_no_person() -> None:
    agent = fp().USER_AGENT
    for word in ("python", "pii", "redaction", "nextcloud", "claude"):
        assert word not in agent.lower()


# -- fetching ------------------------------------------------------------------------------


def test_positive_control_matching_files_land_with_a_run_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    one, two = b"PK zip bytes", b"%PDF-1.7 bytes"
    first = _entry("a", one, host="static.data.gouv.fr", licence="CC-BY-ND-4.0", derivative_may_be_published=False)
    second = _entry("b", two)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, first, second))
    out = tmp_path / "out"
    opener = FakeOpener({first["url"]: one, second["url"]: two})

    assert module.main([str(out)], opener) == 0

    assert (out / "a.pdf").read_bytes() == one
    assert (out / "b.pdf").read_bytes() == two
    assert not list(out.glob("*.tmp"))
    manifest = json.loads((out / module.MANIFEST).read_text(encoding="utf-8"))
    assert [entry["id"] for entry in manifest["files"]] == ["a", "b"]
    assert manifest["files"][0] == {
        "id": "a",
        "name": "a.pdf",
        "host": "static.data.gouv.fr",
        "url": first["url"],
        "bytes": len(one),
        "sha256": _sha(one),
        "format": "pdf",
        "doctype": "protokoll",
        "language": "en",
        "licence": "CC-BY-ND-4.0",
        "legal_basis": "test basis, long enough to be a real sentence",
        "personal_data": "none",
        "derivative_may_be_published": False,
        "fetched": "2026-12-18",
    }
    assert all(req.get_header("User-agent") == module.USER_AGENT for req in opener.asked)


def test_the_run_manifest_carries_licence_legal_basis_personal_data_and_the_derivative_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    data = b"bytes"
    entry = _entry("a", data, licence="CC-BY-ND-4.0", derivative_may_be_published=False, personal_data="contains")
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    out = tmp_path / "out"
    assert module.main([str(out)], FakeOpener({entry["url"]: data})) == 0
    written = json.loads((out / module.MANIFEST).read_text(encoding="utf-8"))["files"][0]
    for field in ("licence", "legal_basis", "personal_data", "derivative_may_be_published"):
        assert field in written


def test_counter_check_one_byte_more_than_the_table_ends_red(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = fp()
    good = b"0123456789"
    entry = _entry("a", good)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    out = tmp_path / "out"
    assert module.main([str(out)], FakeOpener({entry["url"]: good + b"X"})) == 2
    assert not (out / "a.pdf").exists()
    assert not (out / "a.pdf.tmp").exists()


def test_a_download_larger_than_the_table_stops_early_and_leaves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    good = b"x" * 10
    entry = _entry("a", good)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    monkeypatch.setattr(module, "BLOCK", 4)
    out = tmp_path / "out"
    opener = FakeOpener({entry["url"]: b"x" * 1000})
    assert module.main([str(out)], opener) == 2
    assert not (out / "a.pdf").exists()
    assert not (out / "a.pdf.tmp").exists()
    assert opener.responses[0].taken <= 12


def test_a_short_download_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = fp()
    good = b"0123456789"
    entry = _entry("a", good)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    out = tmp_path / "out"
    assert module.main([str(out)], FakeOpener({entry["url"]: good[:5]})) == 2
    assert not (out / "a.pdf").exists()


def test_a_file_with_a_wrong_hash_is_never_moved_into_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = fp()
    good = b"good bytes"
    entry = _entry("a", good)
    later = _entry("b", b"later")
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry, later))
    out = tmp_path / "out"
    opener = FakeOpener({entry["url"]: b"evil bytes", later["url"]: b"later"})
    assert module.main([str(out)], opener) == 2
    assert list(out.iterdir()) == []
    assert len(opener.asked) == 1
    err = capsys.readouterr().err
    assert "a.pdf" in err
    assert "checksum" in err


def test_a_final_url_on_a_foreign_host_is_refused_without_its_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = fp()
    good = b"bytes"
    entry = _entry("a", good)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    out = tmp_path / "out"
    opener = FakeOpener({entry["url"]: good}, final_url={entry["url"]: "https://evil.example/secret?q=1"})
    assert module.main([str(out)], opener) == 2
    assert not (out / "a.pdf").exists()
    err = capsys.readouterr().err
    assert "host evil.example" in err
    assert "secret" not in err


def test_a_cached_file_with_the_right_hash_is_kept_and_hashed_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    good = b"cached"
    entry = _entry("a", good)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    out = tmp_path / "out"
    opener = FakeOpener({entry["url"]: good})
    assert module.main([str(out)], opener) == 0
    opener.asked.clear()
    assert module.main([str(out)], opener) == 0
    assert opener.asked == []
    assert (out / "a.pdf").read_bytes() == good


def test_a_tampered_cache_is_fetched_again_and_a_cache_that_cannot_be_repaired_is_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = fp()
    good = b"original"
    entry = _entry("a", good)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.pdf").write_bytes(b"evil!!!!")  # same size, other bytes
    opener = FakeOpener({entry["url"]: good})
    assert module.main([str(out)], opener) == 0
    assert (out / "a.pdf").read_bytes() == good

    (out / "a.pdf").write_bytes(b"evil!!!!")
    assert module.main([str(out)], FakeOpener({entry["url"]: b"still ev"})) == 2
    assert not (out / "a.pdf").exists()


def test_a_target_inside_the_repository_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = fp()
    entry = _entry("a", b"bytes")
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    opener = FakeOpener({entry["url"]: b"bytes"})
    assert module.main([str(REPO_ROOT / "ci" / "corpus" / "out")], opener) == 2
    assert "repository" in capsys.readouterr().err
    assert opener.asked == []
    assert not (REPO_ROOT / "ci" / "corpus" / "out").exists()


def test_a_network_error_is_exit_2_and_names_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = fp()
    entry = _entry("a", b"x")
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    assert module.main([str(tmp_path / "out")], BrokenOpener()) == 2
    assert "a.pdf could not be fetched (OSError)" in capsys.readouterr().err


def test_wrong_arguments_are_exit_2() -> None:
    assert fp().main(["a", "b"]) == 2


def test_control_a_clean_run_writes_nothing_to_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = fp()
    data = b"bytes"
    entry = _entry("a", data)
    monkeypatch.setattr(module, "SOURCES", _table_file(tmp_path, entry))
    assert module.main([str(tmp_path / "out")], FakeOpener({entry["url"]: data})) == 0
    assert capsys.readouterr().err == ""
