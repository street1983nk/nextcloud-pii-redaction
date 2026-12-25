"""Der Fremdmodell-Lauf des Holdouts, trocken geprueft (Plan 04-17).

Hier faellt kein einziger echter Aufruf. Geprueft wird, was sich ohne Netz und
ohne Schluessel pruefen laesst, und das ist fast alles: der festgeschriebene
Prompt, das Antwortschema, der Anfragekoerper, das Tor vor dem Versand, die
Stueckelung, die Auswertung von finish_reason, die Artefakte samt SHA256SUMS,
der Wiedergabemodus und die Kostenrechnung.

**Die Kategorienliste kommt nicht aus dem Erzeuger, sondern aus dem Testsatz.**
Prompt und Schema werden gegen die Kategorien gehalten, die in
ci/corpus/local_manifest.json wirklich gezaehlt wurden (die Schluessel aller
gold_counts ueber alle 380 Zeilen), nicht gegen die Konstante des Erzeugers und
nicht gegen die Dateien selbst. Eine Liste, die sich an sich selbst misst,
belegt nichts.

**Der Prompt ist unveraenderlich.** Sein sha256 steht hier als Zahl. Wer v1
aendert, macht diesen Test rot, und das ist der Punkt: eine Aenderung ist
holdout.v2.txt, nie eine Korrektur an v1.
"""

import ast
import dataclasses
import functools
import hashlib
import http.client
import importlib.util
import io
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from email.message import Message
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import BACKEND_ROOT, CI_ROOT
from tests.test_canary_hygiene import plaintext_hits

ANNOTATE: Final = CI_ROOT / "annotate"
PROMPT: Final = ANNOTATE / "prompts" / "holdout.v1.txt"
SCHEMA: Final = ANNOTATE / "schema.json"
LOCAL_MANIFEST: Final = CI_ROOT / "corpus" / "local_manifest.json"

#: Der sha256 von holdout.v1.txt, gemessen am 22.12.2026 beim Festschreiben.
#: Eine Aenderung an v1 macht diesen Test rot; der Weg ist holdout.v2.txt.
PROMPT_SHA256: Final = "d342eb06f9c14c9a469c28780f71d36e83a0ea004aa246d9cceea65082918a4a"
#: Wie viele Zeichen linken Kontext der Prompt verlangt.
CONTEXT_CHARS: Final = 20
#: Die Platzhalter, die der Prompt traegt, und nichts sonst.
PLACEHOLDERS: Final = ("{language}",)
#: Was der Prompt ausschliessen muss, Wort fuer Wort aus Muster 9 der Recherche.
FORBIDDEN_IN_ANSWER: Final = ("Positionen", "Zeichenoffsets", "Zusammenfassung", "Erklärung")
#: Die Sprachen des Testsatzes und ihr Name im Prompt.
LANGUAGE_NAMES: Final = {"de": "Deutsch", "en": "Englisch", "fr": "Französisch"}
#: Die Zeile, hinter der im Prompt die feste Kategorienliste steht.
CATEGORY_HEADING: Final = "Die feste Liste der Kategorien, nichts außerhalb davon:"


def read_bytes(path: Path) -> bytes:
    """Eine Datei als Bytes, gelesen im Test und nie beim Einsammeln (Plan 02-12)."""
    return path.read_bytes()


def schema() -> dict[str, Any]:
    held = json.loads(read_bytes(SCHEMA).decode("utf-8"))
    assert isinstance(held, dict)
    return held


def prompt_text() -> str:
    return read_bytes(PROMPT).decode("utf-8")


def measured_categories() -> list[str]:
    """Die Kategorien, die im Testsatz wirklich gezaehlt wurden: die Schluessel aller gold_counts."""
    held = json.loads(read_bytes(LOCAL_MANIFEST).decode("utf-8"))
    found: set[str] = set()
    for row in held["files"]:
        found |= set(row["gold_counts"])
    assert len(found) > 1, "der Testsatz zaehlt keine Kategorien mehr"
    return sorted(found)


def prompt_categories() -> list[str]:
    """Die Kategorien, die im Prompt wirklich unter seiner Ueberschrift stehen, in ihrer Reihenfolge."""
    text = prompt_text()
    head = text.index(CATEGORY_HEADING) + len(CATEGORY_HEADING)
    block = text[head:].split("\n\n", 1)[0]
    return [word for word in re.split(r"[,\s]+", block) if word]


def named_fields(node: Any) -> list[str]:
    """Jede Stelle des Schemas, die Felder beschreibt, aber zusaetzliche Felder erlaubt."""
    found: list[str] = []
    if isinstance(node, dict):
        if node.get("type") == "object" and node.get("additionalProperties") is not False:
            found.append(str(node.get("title") or node.get("description") or "ein Objekt"))
        for value in node.values():
            found += named_fields(value)
    elif isinstance(node, list):
        for value in node:
            found += named_fields(value)
    return found


# -- der Prompt ----------------------------------------------------------------------------


def test_prompt_is_pinned_by_its_digest_and_a_change_is_v2() -> None:
    raw = read_bytes(PROMPT)

    assert hashlib.sha256(raw).hexdigest() == PROMPT_SHA256
    assert PROMPT.name == "holdout.v1.txt"
    assert not (ANNOTATE / "prompts" / "holdout.v2.txt").exists(), "v2 existiert: dann gehoert sie in den Lauf"
    # Gegenkontrolle: die Pruefung sieht eine Aenderung von einem einzigen Zeichen.
    assert hashlib.sha256(raw + b" ").hexdigest() != PROMPT_SHA256


def test_prompt_is_utf8_with_real_umlauts_and_unix_line_ends() -> None:
    raw = read_bytes(PROMPT)
    text = raw.decode("utf-8")

    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    # Deutsche Prosa an ein Sprachmodell: echte Umlaute, keine ASCII-Schreibweise.
    assert [word for word in ("ausschliesslich", "natuerliche", "oeffentlichen", "fuer") if word in text] == []
    assert all(mark in text for mark in ("ö", "ü", "ä", "ß"))


def test_prompt_names_every_measured_category_and_nothing_else() -> None:
    listed = prompt_categories()

    # Jede Kategorie genau einmal: eine doppelte Nennung waere eine zweite Liste.
    assert sorted(listed) == measured_categories()
    # Und jede steht im ganzen Prompt genau einmal, also nur in dieser Liste.
    text = prompt_text()
    assert {name: text.count(name) for name in listed if text.count(name) != 1} == {}


def test_prompt_demands_json_a_verbatim_string_context_and_truncated() -> None:
    text = prompt_text()

    assert "JSON" in text
    assert "JSON-Schema" in text
    assert '"text"' in text
    assert '"category"' in text
    assert '"left_context"' in text
    assert f"die {CONTEXT_CHARS} Zeichen" in text
    assert '"truncated" auf true' in text
    assert "wörtliche Zeichenkette" in text


def test_prompt_forbids_positions_and_prose() -> None:
    # Der Zeilenumbruch des Prompts gehoert nicht zum Tor: gesucht wird im geglaetteten Text.
    text = re.sub(r"\s+", " ", prompt_text())

    lowered = text.lower()
    assert [word for word in FORBIDDEN_IN_ANSWER if f"keine {word.lower()}" not in lowered] == []
    assert "kein Markdown" in text


def test_prompt_carries_exactly_one_placeholder_and_it_is_the_language() -> None:
    text = prompt_text()

    assert re.findall(r"\{[a-z_]+\}", text) == list(PLACEHOLDERS)
    assert "Die Sprache des Dokuments ist {language}." in text
    # Dreisprachig aufrufbar: der Prompt selbst bleibt deutsch und nennt die Sprache.
    for name in LANGUAGE_NAMES.values():
        rendered = text.replace("{language}", name)
        assert f"ist {name}." in rendered
        assert "{language}" not in rendered


# -- das Schema ----------------------------------------------------------------------------


def test_prompt_and_schema_name_the_same_fixed_category_list() -> None:
    held = schema()
    enum = held["properties"]["findings"]["items"]["properties"]["category"]["enum"]

    assert sorted(enum) == measured_categories()
    # Dieselbe Reihenfolge wie im Prompt: zwei Reihenfolgen waeren zwei Listen.
    assert enum == prompt_categories()


def test_schema_fixes_the_fields_and_forbids_additional_ones() -> None:
    held = schema()
    findings = held["properties"]["findings"]["items"]

    assert sorted(held["properties"]) == ["findings", "truncated"]
    assert sorted(held["required"]) == ["findings", "truncated"]
    assert held["additionalProperties"] is False
    assert sorted(findings["properties"]) == ["category", "left_context", "text"]
    assert sorted(findings["required"]) == ["category", "left_context", "text"]
    assert findings["additionalProperties"] is False
    assert held["properties"]["truncated"]["type"] == "boolean"
    assert held["properties"]["findings"]["type"] == "array"
    assert named_fields(held) == []


def test_schema_self_the_gate_sees_an_object_that_lets_anything_in() -> None:
    """Gegenkontrolle auf einer Kopie: ohne additionalProperties false faellt die Pruefung auf."""
    held = schema()
    held["properties"]["findings"]["items"].pop("additionalProperties")

    assert len(named_fields(held)) == 1


def test_schema_is_json_with_unix_line_ends_and_no_trailing_space() -> None:
    raw = read_bytes(SCHEMA)

    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    assert [line for line in raw.decode("utf-8").splitlines() if line != line.rstrip()] == []
    assert json.loads(raw.decode("utf-8"))["title"] == "pii-holdout-annotation-v1"


@pytest.mark.parametrize("path", [PROMPT, SCHEMA])
def test_both_files_lie_under_ci_annotate(path: Path) -> None:
    assert path.is_file()
    assert ANNOTATE in path.parents


# -- der Lauf: Werkzeug fuer die trockene Pruefung -------------------------------------------


ASK: Final = ANNOTATE / "ask_models.py"
MERGE: Final = ANNOTATE / "merge.py"
#: Die Skripte dieses Pakets, die das Importtor abgeht.
SCRIPTS: Final = (ASK, MERGE)
FIXTURES: Final = Path(__file__).resolve().parent / "fixtures" / "annotate"
#: Der Text, an dem gemessen wird. Kunstpersonen, und "Anna Beispiel" steht zweimal
#: darin: genau daran zeigt sich, ob der linke Kontext die Mehrdeutigkeit loest.
SAMPLE_TEXT: Final = (
    "Vorgang 7/2026\n"
    "Sehr geehrte Frau Anna Beispiel, Ihr Antrag wird beschieden.\n"
    "Die Erstattung geht an Anna Beispiel, Musterweg 3, 20095 Hamburg.\n"
)


@functools.cache
def ask() -> ModuleType:
    """ci/annotate/ask_models.py als Modul, im Test geladen und nie beim Einsammeln."""
    spec = importlib.util.spec_from_file_location("ci_annotate_ask_models", ASK)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Answer:
    """Eine Antwort des eingesetzten Openers; zaehlt mit, wie viele Bytes gelesen wurden."""

    def __init__(self, data: bytes, url: str) -> None:
        self.data = data
        self.url = url
        self.taken = 0

    def read(self, size: int | None = -1) -> bytes:
        del size
        self.taken += len(self.data)
        return self.data

    def geturl(self) -> str:
        return self.url

    def __enter__(self) -> "Answer":
        return self

    def __exit__(self, *_exc: object) -> None:
        return None


def model_record(model: Any) -> bytes:
    """Die Antwort des Modellabrufs, in der Form des jeweiligen Anbieters (04-API-FORM.md)."""
    if model.kind == "gemini":
        held = {"name": f"models/{model.name}", "displayName": "Kunstbeleg", "supportedGenerationMethods": []}
    else:
        held = {"id": model.name, "object": "model", "owned_by": "kunstbeleg"}
    return json.dumps(held).encode("utf-8")


def known_models() -> tuple[Any, ...]:
    """Die zwei Modelle des Holdout-Laufs; seit Plan 04-34 fragt auch die Probe keine anderen."""
    return tuple(ask().MODELS)


def model_records() -> dict[str, bytes]:
    """Die Antwort jedes Gueltigkeitsabrufs, je Host dieses Abrufs."""
    return {urllib.parse.urlsplit(model.check_url).hostname or "": model_record(model) for model in known_models()}


class FakeOpener:
    """Antwortet jedem Aufruf mit der eingefrorenen Antwort seines Modells; merkt sich alles.

    Ein GET ist der Gueltigkeitsabruf vor dem Oeffnen (Plan 04-20, Fix B): er zaehlt in
    checked, nie in sent, denn sent sind die bezahlten Aufrufe mit Dokumenttext. refuse
    nennt je Host einen HTTP-Status, mit dem der Abruf abgewiesen wird.
    """

    def __init__(
        self,
        bodies: dict[str, bytes] | None = None,
        records: dict[str, bytes] | None = None,
        refuse: dict[str, int] | None = None,
    ) -> None:
        self.bodies = bodies or frozen_answers()
        self.records = records or model_records()
        self.refuse = refuse or {}
        self.asked: list[urllib.request.Request] = []
        self.checked: list[urllib.request.Request] = []

    def open(self, req: urllib.request.Request, timeout: float) -> Answer:
        assert timeout > 0
        host = urllib.parse.urlsplit(req.get_full_url()).hostname or ""
        if req.get_method() == "GET":
            self.checked.append(req)
            if host in self.refuse:
                raise urllib.error.HTTPError(req.get_full_url(), self.refuse[host], "refused", Message(), None)
            return Answer(self.records[host], req.get_full_url())
        self.asked.append(req)
        return Answer(self.bodies[host], req.get_full_url())

    @property
    def sent(self) -> int:
        return len(self.asked)


def sent_bodies(opener: FakeOpener) -> list[bytes]:
    """Der Koerper jeder Anfrage, die wirklich hinausging."""
    return [data for req in opener.asked if isinstance(data := req.data, bytes)]


def frozen_answers() -> dict[str, bytes]:
    """Die beiden eingefrorenen Beispielantworten, je Host des Modells."""
    return {model.host: (FIXTURES / f"response.{model.name}.json").read_bytes() for model in known_models()}


def row(**changes: Any) -> dict[str, Any]:
    """Eine Manifestzeile, wie local_manifest.py sie schreibt; nur die Felder des Tors."""
    made = {
        "path": "documents/de-hol-txt-bescheid-01.txt",
        "sha256": "",
        "bytes": 0,
        "doc_id": "de-hol-txt-bescheid-01",
        "part": "holdout",
        "language": "de",
        "format": "docx",
        "doctype": "bescheid",
        "source_id": "de-bescheid-01",
        "structure_source": "self_written",
        "derivative_may_be_published": True,
        "verbatim_share": 0.0,
        "personal_data": "none",
        "public": True,
        "gold_spans": 4,
    }
    made.update(changes)
    return made


def make_testset(folder: Path, texts: dict[str, str], **changes: Any) -> dict[str, Any]:
    """Ein Testsatz auf der Platte plus das Manifest dazu, sha256 aus den Dateien gemessen."""
    (folder / "documents").mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for name, text in texts.items():
        target = folder / "documents" / name
        target.write_text(text, encoding="utf-8", newline="\n")
        raw = target.read_bytes()
        rows.append(
            row(
                path=f"documents/{name}",
                sha256=hashlib.sha256(raw).hexdigest(),
                bytes=len(raw),
                doc_id=name.rsplit(".", 1)[0],
                format=name.rsplit(".", 1)[-1],
                **changes,
            )
        )
    return {"documents": len(rows), "files": rows}


def with_manifest(monkeypatch: pytest.MonkeyPatch, folder: Path, held: dict[str, Any]) -> Path:
    """Das Manifest neben den Testsatz legen und das Modul darauf zeigen lassen."""
    target = folder / "local_manifest.json"
    target.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(ask(), "LOCAL_MANIFEST", target)
    return target


def with_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for model in ask().MODELS:
        monkeypatch.setenv(model.key_var, f"not-a-real-key-{model.name}")


def plain_reader(path: Path) -> str:
    """Der Leser der Tests: die Datei als Text, ohne jede Dokumentbibliothek."""
    return path.read_text(encoding="utf-8")


def run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    texts: dict[str, str] | None = None,
    opener: Any = None,
    max_usd: str = "5",
    **changes: Any,
) -> tuple[int, Any]:
    """Ein ganzer Lauf gegen einen eingesetzten Opener; gibt Exit-Code und Opener zurueck."""
    folder = tmp_path / "testset"
    runs = tmp_path / "runs"
    held = make_testset(folder, texts or {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT}, **changes)
    with_manifest(monkeypatch, folder, held)
    with_keys(monkeypatch)
    used = FakeOpener() if opener is None else opener
    code = ask().main([str(folder), str(runs), f"--max-usd={max_usd}"], opener=used, reader=plain_reader)
    return (code, used)


def only_run(runs: Path) -> Path:
    found = sorted(path for path in runs.iterdir() if path.is_dir())
    assert len(found) == 1, found
    return found[0]


# -- das Tor vor dem Versand ----------------------------------------------------------------


def test_the_gate_restates_the_public_rule_instead_of_trusting_the_flag() -> None:
    """Befund aus Plan 04-16, hier selbst nachgemessen und deshalb hier abgebildet.

    public steht in allen 380 Zeilen auf true, aber nicht wegen der Lizenz: in 144
    Zeilen steht derivative_may_be_published auf false, und ihre Oeffentlichkeit
    haengt allein am gemessenen verbatim_share von 0,0. Steigt der in einem
    spaeteren Lauf, kippen genau diese Zeilen. Ein Tor, das nur public liest,
    behauptete eine Rechtsaussage, die es nicht prueft: deshalb rechnet es die
    Regel aus ihren drei Eingaengen nach und verlangt, dass beides uebereinstimmt.
    """
    module = ask()

    # Eine Zeile, die allein am gemessenen woertlichen Anteil haengt: heute oeffentlich.
    carried = row(derivative_may_be_published=False, verbatim_share=0.0)
    assert module.public_by_the_rule(carried) is True
    # Dieselbe Zeile, nachdem ein spaeterer Lauf einen woertlichen Anteil gemessen hat.
    tipped = row(derivative_may_be_published=False, verbatim_share=0.2)
    assert module.public_by_the_rule(tipped) is False
    # Und ein stehengebliebenes public: true faellt dann auf, statt still zu gelten.
    with pytest.raises(module.Refused, match="verbatim_share"):
        module.gate(tipped, b"")


def test_the_measured_shape_of_the_real_manifest_is_the_one_the_gate_assumes() -> None:
    """Gegen das echte Manifest gemessen, nicht gegen die Beschreibung des Plans."""
    held = json.loads(read_bytes(LOCAL_MANIFEST).decode("utf-8"))
    rows = list(held["files"])
    module = ask()

    assert len(rows) == held["documents"]
    # Jede Zeile traegt jedes Feld, das das Tor liest.
    assert [str(entry["path"]) for entry in rows if [f for f in module.GATE_FIELDS if f not in entry]] == []
    # Und jede Zeile besteht die nachgerechnete Regel, nicht nur ihr eigenes Flag.
    assert [str(entry["path"]) for entry in rows if bool(entry["public"]) != module.public_by_the_rule(entry)] == []
    # Die Zahl, an der die Oeffentlichkeit allein am gemessenen Anteil haengt.
    only_measured = [entry for entry in rows if not entry["derivative_may_be_published"]]
    assert len(only_measured) == 144
    assert {float(entry["verbatim_share"]) for entry in only_measured} == {0.0}


@pytest.mark.parametrize("field", ["public", "personal_data", "derivative_may_be_published", "verbatim_share"])
def test_a_missing_field_is_a_refusal_and_never_counts_as_none(field: str) -> None:
    module = ask()
    broken = row()
    broken.pop(field)

    with pytest.raises(module.Refused, match=field):
        module.gate(broken, b"")


@pytest.mark.parametrize(
    "changes",
    [
        {"personal_data": "contains"},
        {"public": False},
        {"personal_data": "unknown"},
    ],
)
def test_a_row_that_may_not_leave_this_machine_is_refused(changes: dict[str, Any]) -> None:
    module = ask()

    with pytest.raises(module.Refused):
        module.gate(row(**changes), b"")


def test_a_file_whose_digest_differs_from_the_manifest_is_refused() -> None:
    module = ask()
    raw = b"other bytes than the manifest knows"
    carried = row(sha256=hashlib.sha256(b"the bytes of the manifest").hexdigest())

    with pytest.raises(module.Refused, match="sha256"):
        module.gate(carried, raw)
    # Positivkontrolle: mit den richtigen Bytes laesst dasselbe Tor die Zeile durch.
    module.gate(row(sha256=hashlib.sha256(raw).hexdigest()), raw)


def test_a_document_without_a_manifest_row_is_never_sent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    folder = tmp_path / "testset"
    held = make_testset(folder, {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT})
    (folder / "documents" / "stray.txt").write_text(SAMPLE_TEXT, encoding="utf-8", newline="\n")
    with_manifest(monkeypatch, folder, held)
    with_keys(monkeypatch)
    opener = FakeOpener()

    code = ask().main([str(folder), str(tmp_path / "runs"), "--max-usd=5"], opener=opener, reader=plain_reader)

    assert code == 2
    assert opener.sent == 0


def test_one_of_ten_that_may_not_leave_stops_the_whole_run_before_any_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Die Gegenkontrolle des Tors: es sieht nicht nur hin, es haelt auch an.

    Der Plan erwartete hier neun versandte Dokumente und einen Abbruch beim zehnten.
    Dieser Lauf schickt NULL. Das Tor laeuft ueber den ganzen Satz, bevor der erste
    Aufruf hinausgeht, und ein einziges gesperrtes Dokument haelt alles an. Der
    Unterschied ist kein Detail: mit dem Abbruch mitten im Lauf waeren neun
    Dokumente und ihre Kosten schon draussen, und die Kostenanzeige vor dem Lauf
    (die denselben Satz voraussetzt) waere eine Zahl ueber einen Satz, den es so nie
    gab. Fail closed vor dem ersten Byte ist das engere Tor, also gilt es.
    """
    folder = tmp_path / "testset"
    texts = {f"de-hol-txt-bescheid-{number:02d}.txt": SAMPLE_TEXT for number in range(1, 11)}
    held = make_testset(folder, texts)
    held["files"][-1]["public"] = False
    with_manifest(monkeypatch, folder, held)
    with_keys(monkeypatch)
    opener = FakeOpener()

    code = ask().main([str(folder), str(tmp_path / "runs"), "--max-usd=5"], opener=opener, reader=plain_reader)

    assert code == 2
    assert opener.sent == 0
    said = capsys.readouterr()
    # Neun Zeilen "ok", dann der Abbruch: das Tor hat wirklich jedes Dokument gesehen.
    assert len([line for line in said.out.splitlines() if line.startswith("ANNOTATE-GATE")]) == 9
    assert "public false" in said.err
    assert "ANNOTATE-COST" not in said.out


# -- Schluessel und Netzziele -----------------------------------------------------------------


def test_without_a_key_the_run_stops_and_names_plan_04_19(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "testset"
    with_manifest(monkeypatch, folder, make_testset(folder, {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT}))
    for model in ask().MODELS:
        monkeypatch.delenv(model.key_var, raising=False)
    opener = FakeOpener()

    code = ask().main([str(folder), str(tmp_path / "runs"), "--max-usd=5"], opener=opener, reader=plain_reader)

    assert code == 2
    assert opener.sent == 0
    said = capsys.readouterr()
    assert "04-19" in said.err
    assert all(model.key_var in said.err for model in ask().MODELS)


def test_the_key_is_taken_from_the_environment_and_never_written_anywhere(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = "sk-this-value-must-never-be-printed"  # noqa: S105 - ein Testwert, nie ein echter Schluessel
    folder = tmp_path / "testset"
    runs = tmp_path / "runs"
    with_manifest(monkeypatch, folder, make_testset(folder, {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT}))
    for model in ask().MODELS:
        monkeypatch.setenv(model.key_var, secret)
    opener = FakeOpener()

    code = ask().main([str(folder), str(runs), "--max-usd=5"], opener=opener, reader=plain_reader)

    assert code == 0
    said = capsys.readouterr()
    assert secret not in said.out + said.err
    written = "".join(path.read_text(encoding="utf-8") for path in only_run(runs).rglob("*") if path.is_file())
    assert secret not in written
    # Positivkontrolle: der Schluessel stand wirklich im Kopf jeder Anfrage.
    heads = [str(req.headers) for req in opener.asked]
    assert [head for head in heads if secret not in head] == []


@pytest.mark.parametrize(
    "url",
    [
        "http://generativelanguage.googleapis.com/v1beta/x",
        "https://evil.example/v1beta/x",
        "https://generativelanguage.googleapis.com.evil.example/v1beta/x",
        "https://generativelanguage.googleapis.com:8443/v1beta/x",
        "https://user@generativelanguage.googleapis.com/v1beta/x",
    ],
)
def test_only_the_two_api_hosts_over_https_are_allowed(url: str) -> None:
    assert ask().host_allowed(url) is False


def test_every_model_url_is_allowed_and_the_two_hosts_are_the_allowlist() -> None:
    module = ask()

    assert len(module.MODELS) == 2
    assert {model.host for model in module.MODELS} == set(module.ALLOWED_HOSTS)
    for model in module.MODELS:
        assert module.host_allowed(model.url), model.url


def test_a_target_outside_the_two_hosts_ends_the_run_with_two(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    module = ask()
    moved = (dataclasses.replace(module.MODELS[0], url="https://evil.example/v1/x"), module.MODELS[1])
    monkeypatch.setattr(module, "MODELS", moved)
    opener = FakeOpener({"evil.example": b"{}", module.MODELS[1].host: frozen_answers()[module.MODELS[1].host]})

    code, used = run(monkeypatch, tmp_path, opener=opener)

    assert code == 2
    assert used.sent == 0


# -- der Anfragekoerper ----------------------------------------------------------------------


def test_the_body_names_model_parameters_and_schema_and_is_byte_identical_twice() -> None:
    module = ask()
    model = module.MODELS[0]
    prompt = module.prompt_for("de")

    first = module.body_bytes(model, prompt, SAMPLE_TEXT)
    second = module.body_bytes(model, prompt, SAMPLE_TEXT)

    assert first == second
    held = json.loads(first.decode("utf-8"))
    # Bei Gemini nennt die Adresse das Modell und der Koerper nicht: so stehen die
    # REST-Beispiele des Anbieters, und ein zweites Mal im Koerper waere eine Annahme.
    assert model.kind == "gemini"
    assert model.name in model.url
    assert "model" not in held
    assert json.dumps(module.schema(), sort_keys=True) in json.dumps(held, sort_keys=True)
    assert SAMPLE_TEXT in held["contents"][0]["parts"][0]["text"]
    # Eine andere Sprache ergibt andere Bytes: der Prompt steckt wirklich darin.
    assert module.body_bytes(model, module.prompt_for("fr"), SAMPLE_TEXT) != first


def test_both_models_get_a_body_of_their_own_shape_and_the_schema_in_it() -> None:
    module = ask()
    by_kind = {model.kind: module.body(model, module.prompt_for("de"), SAMPLE_TEXT) for model in module.MODELS}

    gemini, openai = by_kind["gemini"], by_kind["openai"]

    # Gemini: der heutige Weg der Anbieterdoku, nicht das abgekuendigte responseSchema.
    assert gemini["generationConfig"] == {
        "maxOutputTokens": module.MAX_OUTPUT_TOKENS,
        "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": module.schema()}},
        "thinkingConfig": {"thinkingLevel": "LOW"},
    }
    # OpenAI: das Modell steht im Koerper, das Schema im strikten Format.
    assert openai["model"] == "gpt-6.1-sol"
    assert openai["text"]["format"]["type"] == "json_schema"
    assert openai["text"]["format"]["strict"] is True
    assert openai["text"]["format"]["schema"] == module.schema()
    for held in by_kind.values():
        assert "PERSON" in json.dumps(held, sort_keys=True), "das Schema steckt nicht im Koerper"


#: Felder, die laut Anbieterdoku vom 22.12.2026 nicht in den Koerper gehoeren
#: (04-API-FORM.md): gpt-6.1-sol nimmt temperature nicht an, fuer Gemini 3 sollen die
#: Stichprobenparameter aus jeder Anfrage heraus, candidateCount wird dort nicht
#: unterstuetzt, und responseSchema samt responseMimeType ist abgekuendigt.
REFUSED_BY_THE_PROVIDERS: Final = (
    "temperature",
    "top_p",
    "topP",
    "top_k",
    "topK",
    "top_logprobs",
    "candidateCount",
    "responseSchema",
    "responseMimeType",
)


def keys_of(held: Any) -> set[str]:
    """Jeder Schluessel eines Koerpers, in jeder Tiefe; das Antwortschema ist nicht Teil der Frage."""
    if isinstance(held, dict):
        found = set(held)
        for name, value in held.items():
            if name != "schema":
                found |= keys_of(value)
        return found
    if isinstance(held, list):
        return set().union(*(keys_of(item) for item in held)) if held else set()
    return set()


def test_no_body_carries_a_parameter_the_provider_refuses_or_has_retired() -> None:
    module = ask()

    for model in module.MODELS:
        held = module.body(model, module.prompt_for("de"), SAMPLE_TEXT)
        assert sorted(keys_of(held) & set(REFUSED_BY_THE_PROVIDERS)) == [], model.name


def test_no_body_lets_the_provider_keep_the_request() -> None:
    # Beide Schnittstellen speichern ohne dieses Feld: OpenAI mindestens 30 Tage, Gemini bei
    # neuen Projekten 55 Tage (04-TERMS.md Abschnitt 2). False muss dastehen; ein fehlendes
    # Feld waere die Vorgabe des Anbieters, und die heisst speichern.
    module = ask()

    for model in module.MODELS:
        held = module.body(model, module.prompt_for("de"), SAMPLE_TEXT)
        assert held.get("store") is False, model.name


def test_the_request_record_names_the_storage_setting_and_no_sampling_parameter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runs = tmp_path / "runs"
    code, _ = run(monkeypatch, tmp_path)

    assert code == 0
    held = json.loads((only_run(runs) / "request.json").read_text(encoding="utf-8"))
    assert [model["name"] for model in held["models"] if model.get("store") is not False] == []
    assert [model["name"] for model in held["models"] if "temperature" in model] == []


def test_the_request_record_carries_the_prompt_digest_and_every_document_digest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runs = tmp_path / "runs"
    code, _ = run(monkeypatch, tmp_path)

    assert code == 0
    held = json.loads((only_run(runs) / "request.json").read_text(encoding="utf-8"))
    assert held["prompt_sha256"] == PROMPT_SHA256
    assert held["prompt_file"] == "prompt.v1.txt"
    assert sorted(model["name"] for model in held["models"]) == sorted(m.name for m in ask().MODELS)
    assert [doc for doc in held["documents"] if not re.fullmatch(r"[0-9a-f]{64}", doc["sha256"])] == []
    assert [doc for doc in held["documents"] if "body_sha256" not in doc["requests"][0]] == []
    # Kein Zeitstempel: das Artefakt bleibt zwischen zwei gleichen Laeufen byteweise gleich.
    assert [key for key in held if key.endswith("_at") or key in ("at", "date", "created")] == []
    assert re.search(r"\d{4}-\d{2}-\d{2}", json.dumps(held)) is None


# -- Stueckelung -------------------------------------------------------------------------


def test_a_long_document_is_cut_with_an_overlap_that_carries_every_span() -> None:
    module = ask()
    text = "a" * (module.CHUNK_CHARS * 2 + 11)

    pieces = module.chunks(text)

    assert len(pieces) > 2
    assert pieces[0][0] == 0
    assert "".join(piece for _, piece in pieces[:1]) == text[: module.CHUNK_CHARS]
    # Jedes Stueck sitzt an der Stelle, die es nennt, und keines ist laenger als erlaubt.
    assert [start for start, piece in pieces if text[start : start + len(piece)] != piece] == []
    assert [piece for _, piece in pieces if len(piece) > module.CHUNK_CHARS] == []
    # Die Ueberlappung ist wirklich da und traegt mehr als jeden erwarteten Wert.
    assert pieces[1][0] == module.CHUNK_CHARS - module.OVERLAP_CHARS
    assert module.OVERLAP_CHARS > module.LONGEST_VALUE_CHARS + CONTEXT_CHARS
    # Und das letzte Stueck endet am Text, nicht davor.
    assert pieces[-1][0] + len(pieces[-1][1]) == len(text)


def test_a_span_cut_by_a_chunk_border_is_whole_in_the_next_chunk() -> None:
    """Wozu die Ueberlappung da ist: die Spanne, die Stueck eins zerschneidet, steht ganz in Stueck zwei."""
    module = ask()
    filler = "x" * (module.CHUNK_CHARS - 10)
    text = f"{filler}Anna Beispiel wohnt dort. " + "y" * module.CHUNK_CHARS

    pieces = module.chunks(text)

    # Stueck eins zerschneidet den Namen wirklich; ohne Ueberlappung waere er verloren.
    assert "Anna Beispiel" not in pieces[0][1]
    assert pieces[0][1].endswith("Anna Beisp")
    assert [piece for _, piece in pieces if "Anna Beispiel" in piece] != []


def test_a_span_inside_the_overlap_is_counted_once_and_not_twice() -> None:
    module = ask()
    # Mitten in die Ueberlappung gesetzt: beide Stuecke tragen sie ganz.
    filler = "x" * (module.CHUNK_CHARS - module.OVERLAP_CHARS // 2)
    text = f"{filler}Anna Beispiel wohnt dort. " + "y" * module.CHUNK_CHARS
    finding = {"text": "Anna Beispiel", "category": "PERSON", "left_context": filler[-CONTEXT_CHARS:]}

    pieces = module.chunks(text)
    found = [piece for _, piece in pieces if "Anna Beispiel" in piece]
    spans, wrong = module.spans_of("doc", "model", text, [finding, finding])

    # Die Spanne steht in zwei Stuecken, wird aber genau einmal gezaehlt.
    assert len(found) == 2
    assert wrong == []
    assert len(spans) == 1
    assert (spans[0].start, spans[0].end) == (len(filler), len(filler) + len("Anna Beispiel"))


# -- stilles Abschneiden ---------------------------------------------------------------------


def test_a_finish_reason_other_than_the_success_value_fails_the_run() -> None:
    module = ask()
    for model in module.MODELS:
        raw = json.loads((FIXTURES / f"response.{model.name}.json").read_text(encoding="utf-8"))
        broken = json.loads(json.dumps(raw).replace(model.success, "MAX_TOKENS").replace("completed", "incomplete"))

        with pytest.raises(module.RunFailed):
            module.answer_of(model, broken)
        # Positivkontrolle: unveraendert geht dieselbe Antwort durch.
        assert module.answer_of(model, raw)["truncated"] is False


def test_truncated_true_fails_the_run_and_its_findings_are_not_used(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    bodies = {
        host: raw.replace(b'"truncated": false', b'"truncated": true').replace(
            b'\\"truncated\\": false', b'\\"truncated\\": true'
        )
        for host, raw in frozen_answers().items()
    }

    code, used = run(monkeypatch, tmp_path, opener=FakeOpener(bodies))

    assert code == 2
    assert used.sent >= 1, "der Abbruch kam erst nach der Antwort, nicht vor dem Aufruf"
    # Seit Plan 04-20 (Fix A) bleibt der Teilordner stehen: die bezahlte Antwort ist darin,
    # eine Fehlerdatei sagt, woran der Lauf scheiterte, und seine Spannen zaehlen nirgends.
    folder = only_run(tmp_path / "runs")
    failure = json.loads((folder / ask().FAILURE).read_text(encoding="utf-8"))
    assert failure["failed"] is True
    assert failure["error"] == "RunFailed"
    assert failure["call"] == 1
    assert ask().verify_sums(folder) == []
    assert len([path for path in folder.iterdir() if path.name.startswith("response.")]) == 1


def test_a_body_that_is_cut_off_mid_json_fails_instead_of_counting_short(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    bodies = {host: raw[: len(raw) // 2] for host, raw in frozen_answers().items()}

    code, _ = run(monkeypatch, tmp_path, opener=FakeOpener(bodies))

    assert code == 2


def test_a_chunk_longer_than_the_limit_is_refused_before_it_is_sent() -> None:
    module = ask()
    model = module.MODELS[0]

    with pytest.raises(module.Refused, match="Zeichen"):
        module.body(model, module.prompt_for("de"), "a" * (module.CHUNK_CHARS + 1))


# -- die lokale Suche ------------------------------------------------------------------------


def test_the_string_is_searched_locally_and_the_context_resolves_the_ambiguity() -> None:
    module = ask()
    findings = [
        {"text": "Anna Beispiel", "category": "PERSON", "left_context": "Sehr geehrte Frau "},
        {"text": "Anna Beispiel", "category": "PERSON", "left_context": "ung geht an "},
    ]

    spans, wrong = module.spans_of("doc", "model", SAMPLE_TEXT, findings)

    assert wrong == []
    assert len(spans) == 2
    assert [SAMPLE_TEXT[span.start : span.end] for span in spans] == ["Anna Beispiel", "Anna Beispiel"]
    assert spans[0].start != spans[1].start


def test_a_string_that_is_not_in_the_document_counts_as_a_contradiction_not_a_hit() -> None:
    module = ask()
    findings = [{"text": "Bernd Erfunden", "category": "PERSON", "left_context": "an "}]

    spans, wrong = module.spans_of("doc", "model", SAMPLE_TEXT, findings)

    assert spans == []
    assert len(wrong) == 1
    assert wrong[0].reason == "not_found"
    assert wrong[0].category == "PERSON"


def test_a_context_that_does_not_resolve_the_ambiguity_is_a_contradiction_too() -> None:
    """Ein leerer Kontext steht nur am Anfang eines Stuecks; mitten im Text loest er nichts."""
    module = ask()
    findings = [{"text": "Anna Beispiel", "category": "PERSON", "left_context": ""}]

    spans, wrong = module.spans_of("doc", "model", SAMPLE_TEXT, findings)

    assert spans == []
    assert [entry.reason for entry in wrong] == ["ambiguous"]
    # Hier ist die Nennung wirklich verloren, und der Widerspruch sagt das.
    assert wrong[0].places == 0
    assert wrong[0].lost is True


def test_a_category_outside_the_fixed_list_is_a_contradiction() -> None:
    module = ask()
    findings = [{"text": "Anna Beispiel", "category": "NICKNAME", "left_context": "Sehr geehrte Frau "}]

    spans, wrong = module.spans_of("doc", "model", SAMPLE_TEXT, findings)

    assert spans == []
    assert [entry.reason for entry in wrong] == ["category"]


#: Eine Kopfzeile, die der Leser auf jeder Seite wiederfindet: derselbe Wert mit denselben
#: 20 Zeichen davor an drei Stellen (Befund Lauf 2: PERSON ambiguous 488 bei Gemini und 474
#: bei GPT; an den drei Probedokumenten vom 24.12.2026 genau dieses Muster, Kopf- und
#: Unterschriftszeile mehrfach im Lesertext).
HEADER_LINE: Final = "Stadt Musterstadt - Sachbearbeitung Amtsleiter Volker Arnold - Betrifft Beispiel\n"
REPEATED_TEXT: Final = (
    HEADER_LINE + "Sehr geehrte Frau Beispiel, Ihr Antrag.\n" + HEADER_LINE + "Seite zwei.\n" + HEADER_LINE
)


def test_a_value_repeated_with_the_same_context_counts_at_every_place_and_stays_a_figure() -> None:
    """Fehler 1 (Plan 04-20): eine wiederholte Nennung fiel als ambiguous ganz weg. Jede Stelle,
    an der Wert und Kontext passen, ist PII; jede zaehlt, und die Zaehlung bleibt als Kennzahl."""
    module = ask()
    value = "Volker Arnold"
    context = HEADER_LINE[: HEADER_LINE.index(value)][-CONTEXT_CHARS:]
    # Das Modell nennt jedes Vorkommen einzeln, wie der Prompt es verlangt, jedes Mal gleich.
    findings = [{"text": value, "category": "PERSON", "left_context": context}] * 3

    spans, wrong = module.spans_of("doc", "model", REPEATED_TEXT, findings)

    places = [found.start() for found in re.finditer(value, REPEATED_TEXT)]
    assert len(places) == 3
    assert [(span.start, span.end) for span in spans] == [(place, place + len(value)) for place in places]
    assert all(REPEATED_TEXT[span.start : span.end] == value for span in spans)
    # Die Kennzahl bleibt, je Nennung ein ambiguous mit der Zahl seiner Stellen, aber kein Verlust.
    assert [entry.reason for entry in wrong] == ["ambiguous"] * 3
    assert [entry.places for entry in wrong] == [3, 3, 3]
    assert not any(entry.lost for entry in wrong)


def test_repeated_names_of_both_models_meet_at_every_place_in_the_merge() -> None:
    """Die Gegenrechnung: was vorher bei beiden Modellen wegfiel, wird jetzt an jeder Stelle einig."""
    value = "Volker Arnold"
    context = HEADER_LINE[: HEADER_LINE.index(value)][-CONTEXT_CHARS:]
    findings = [{"text": value, "category": "PERSON", "left_context": context}] * 3
    by_model = {}
    for model in ask().MODELS:
        spans, _ = ask().spans_of("doc", model.name, REPEATED_TEXT, findings)
        by_model[model.name] = [{**dataclasses.asdict(span), "left_context": context} for span in spans]

    held = fuse().merge(by_model, gold=[])

    assert len(held.candidates) == 3
    assert held.conflicts == ()


def test_a_short_context_at_the_start_of_the_text_picks_the_place_at_the_start() -> None:
    """Kuerzer als 20 Zeichen ist ein Kontext nur am Anfang eines Stuecks echt (Prompt)."""
    module = ask()
    text = "Herr Kahn kam. Dann sprach Herr Kahn."
    findings = [{"text": "Kahn", "category": "PERSON", "left_context": "Herr "}]

    spans, wrong = module.spans_of("doc", "model", text, findings)

    assert [(span.start, span.end) for span in spans] == [(5, 9)]
    assert wrong == []


def test_a_short_context_in_the_middle_still_counts_at_every_matching_place() -> None:
    """Gemessen an der Probe: Modelle geben mitten im Text auch 9 bis 19 Zeichen Kontext."""
    module = ask()
    text = "Ein Satz. Amtsleiter Volker Arnold sprach. Noch ein Satz. Amtsleiter Volker Arnold schrieb."
    findings = [{"text": "Volker Arnold", "category": "PERSON", "left_context": "Amtsleiter "}]

    spans, wrong = module.spans_of("doc", "model", text, findings)

    assert [text[span.start : span.end] for span in spans] == ["Volker Arnold", "Volker Arnold"]
    assert [(entry.reason, entry.places) for entry in wrong] == [("ambiguous", 2)]


def test_a_short_value_with_an_empty_context_is_never_spread_over_the_text() -> None:
    """Negativkontrolle: eine "3" ohne Kontext ist keine Hausnummer an jeder 3 des Texts."""
    module = ask()
    text = "Az. 3/2026, Haus 3, Seite 3 von 3"
    findings = [{"text": "3", "category": "HOUSE_NUMBER", "left_context": ""}]

    spans, wrong = module.spans_of("doc", "model", text, findings)

    assert spans == []
    assert [(entry.reason, entry.places, entry.lost) for entry in wrong] == [("ambiguous", 0, True)]


def test_a_unique_place_stays_exactly_as_before() -> None:
    """Positivkontrolle: der eindeutige Fall aendert sich nicht und traegt keinen Widerspruch."""
    module = ask()
    findings = [{"text": "Anna Beispiel", "category": "PERSON", "left_context": "Sehr geehrte Frau "}]

    spans, wrong = module.spans_of("doc", "model", SAMPLE_TEXT, findings)

    start = SAMPLE_TEXT.index("Anna Beispiel")
    assert [(span.start, span.end, span.category) for span in spans] == [(start, start + 13, "PERSON")]
    assert wrong == []


@pytest.mark.parametrize(
    ("text", "value", "context", "cause"),
    [
        # Der Wert steht nirgends: weder woertlich noch mit anderem Leerraum.
        ("Sehr geehrte Frau Anna Beispiel,", "Bernd Erfunden", "Sehr geehrte Frau ", "absent"),
        # Zeilenumbruch, doppelter Leerraum, Trennstrich am Zeilenende: nur der Leerraum weicht ab.
        ("Sehr geehrte Frau Anna\nBeispiel, Ihr Antrag", "Anna Beispiel", "Sehr geehrte Frau ", "spacing"),
        ("Sehr geehrte Frau Anna  Beispiel, Ihr Antrag", "Anna Beispiel", "Sehr geehrte Frau ", "spacing"),
        ("an Herrn Peter Mueller-\nLuedenscheidt in", "Peter Mueller-Luedenscheidt", "an Herrn ", "spacing"),
        # Der Wert steht da, der Kontext stimmt nur am fernen Rand nicht (Probe: 4 von 7).
        ("Steuer-Identifikationsnummer 47389726109", "47389726109", "ontifikationsnummer ", "context_edge"),
        # Der Wert steht da, der Kontext ist ein anderer (Probe: 3 von 7).
        ("Amtsleiter Volker Arnold", "Volker Arnold", "6 - Sachbearbeitung ", "context"),
    ],
)
def test_a_value_that_is_not_found_stays_not_found_and_names_its_cause(
    text: str, value: str, context: str, cause: str
) -> None:
    """Die lokale Suche bleibt exakt: nie eine erfundene Stelle. Die Ursache ist nur Kennzahl."""
    module = ask()
    findings = [{"text": value, "category": "PERSON", "left_context": context}]

    spans, wrong = module.spans_of("doc", "model", text, findings)

    assert spans == []
    assert [(entry.reason, entry.cause, entry.lost) for entry in wrong] == [("not_found", cause, True)]
    assert module.not_found_cause(text, value, context) == cause


# -- die Artefakte ---------------------------------------------------------------------------


def test_the_run_writes_every_artefact_and_its_sums_are_right(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    runs = tmp_path / "runs"

    code, used = run(monkeypatch, tmp_path)

    assert code == 0
    assert used.sent == len(ask().MODELS)
    folder = only_run(runs)
    names = sorted(path.name for path in folder.iterdir())
    assert "request.json" in names
    assert "prompt.v1.txt" in names
    assert "SHA256SUMS" in names
    assert sorted(name for name in names if name.startswith("response.")) == [
        f"response.{model.name}.de-hol-txt-bescheid-01.01.json" for model in ask().MODELS
    ]
    assert (folder / "prompt.v1.txt").read_bytes() == read_bytes(PROMPT)
    assert ask().verify_sums(folder) == []


def test_a_changed_answer_file_is_caught_by_the_sums(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    code, _ = run(monkeypatch, tmp_path)
    assert code == 0
    folder = only_run(runs)
    target = next(path for path in folder.iterdir() if path.name.startswith("response."))

    target.write_bytes(target.read_bytes().replace(b"Anna Beispiel", b"Anna Beispiei"))

    assert ask().verify_sums(folder) == [target.name]


def test_the_run_folder_is_never_inside_the_repository(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Antworten des Modells werden nie als Datensatz aufgehoben (Anti-Pattern aus Muster 9)."""
    module = ask()
    folder = tmp_path / "testset"
    with_manifest(monkeypatch, folder, make_testset(folder, {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT}))
    with_keys(monkeypatch)
    inside = module.REPO_ROOT / "ci" / "annotate" / "runs"
    opener = FakeOpener()

    code = module.main([str(folder), str(inside)], opener=opener, reader=plain_reader)

    assert code == 2
    assert opener.sent == 0
    assert not inside.exists()


def test_the_run_log_carries_no_document_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = run(monkeypatch, tmp_path)

    assert code == 0
    said = capsys.readouterr()
    assert "Anna Beispiel" not in said.out + said.err
    assert "Musterweg" not in said.out + said.err
    # Positivkontrolle: das Log sagt trotzdem etwas ueber den Lauf.
    assert "ANNOTATE-TOTAL" in said.out


# -- der Wiedergabemodus ----------------------------------------------------------------------


def test_replay_reads_a_frozen_run_and_gives_the_same_spans_without_the_network(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runs = tmp_path / "runs"
    code, _ = run(monkeypatch, tmp_path)
    assert code == 0
    folder = only_run(runs)

    first = ask().replay(folder, tmp_path / "testset", reader=plain_reader)

    assert [(span.model, span.start, span.end, span.category) for span in first.spans] != []
    assert list(first.failed) == []
    # Zweimal wiedergegeben ergibt dasselbe, und kein Opener war je im Spiel.
    second = ask().replay(folder, tmp_path / "testset", reader=plain_reader)
    assert [dataclasses.astuple(span) for span in second.spans] == [dataclasses.astuple(span) for span in first.spans]


def test_replay_refuses_a_run_whose_answers_were_changed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    code, _ = run(monkeypatch, tmp_path)
    assert code == 0
    folder = only_run(runs)
    target = next(path for path in folder.iterdir() if path.name.startswith("response."))
    target.write_bytes(target.read_bytes().replace(b"PERSON", b"CITY  "))

    with pytest.raises(ask().Refused, match="SHA256SUMS"):
        ask().replay(folder, tmp_path / "testset", reader=plain_reader)


def test_replay_refuses_a_document_that_is_no_longer_the_one_of_the_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runs = tmp_path / "runs"
    code, _ = run(monkeypatch, tmp_path)
    assert code == 0
    changed = tmp_path / "testset" / "documents" / "de-hol-txt-bescheid-01.txt"
    changed.write_text(SAMPLE_TEXT.replace("Anna", "Anne"), encoding="utf-8", newline="\n")

    with pytest.raises(ask().Refused, match="sha256"):
        ask().replay(only_run(runs), tmp_path / "testset", reader=plain_reader)


# -- die Kostenanzeige ------------------------------------------------------------------------


def test_the_cost_of_a_full_run_is_the_number_of_plan_04_08() -> None:
    """Nachgerechnet, nicht geschaetzt: 120 Holdout-Dokumente zu je 4.000 Eingabe-Token."""
    module = ask()

    held = module.estimate([16_000] * 120, documents=120)

    assert held["gemini-3.1-pro-preview"]["input_tokens"] == 480_000
    assert held["gemini-3.1-pro-preview"]["output_tokens"] == 240_000
    assert held["gemini-3.1-pro-preview"]["usd"] == pytest.approx(3.84)
    assert held["gpt-6.1-sol"]["usd"] == pytest.approx(3.36)
    assert held["total"]["usd"] == pytest.approx(7.20)


def test_the_cost_is_computed_from_the_real_character_count() -> None:
    module = ask()

    small = module.estimate([4_000], documents=1)
    large = module.estimate([40_000], documents=1)

    assert large["gemini-3.1-pro-preview"]["input_tokens"] == 10 * small["gemini-3.1-pro-preview"]["input_tokens"]
    assert large["total"]["usd"] > small["total"]["usd"]
    assert module.CHARS_PER_TOKEN == 4


def test_the_cost_line_stands_before_the_first_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, used = run(monkeypatch, tmp_path)

    assert code == 0
    assert used.sent > 0
    lines = capsys.readouterr().out.splitlines()
    cost = [number for number, line in enumerate(lines) if line.startswith("ANNOTATE-COST ")]
    calls = [number for number, line in enumerate(lines) if line.startswith("ANNOTATE-CALL ")]
    assert len(cost) == len(ask().MODELS)
    assert calls, "kein einziger Aufruf im Log"
    assert max(cost) < min(calls)
    for model in ask().MODELS:
        assert [line for line in lines if line.startswith("ANNOTATE-COST ") and f"model={model.name}" in line]
    assert [line for line in lines if line.startswith("ANNOTATE-COST ") and "usd=" not in line] == []


# -- keine Produktabhaengigkeit ------------------------------------------------------------------


def test_neither_script_imports_the_product_or_a_document_library() -> None:
    forbidden = ("pii_redaction_backend", "fitz", "pymupdf", "pikepdf", "pypdf", "pdfminer", "cryptography")

    for path in SCRIPTS:
        imported: list[str] = []
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
        assert [name for name in imported if name.split(".")[0] in forbidden] == [], path.name


def test_no_product_file_imports_this_package() -> None:
    """Das AST-Tor in die andere Richtung: der Messteil bleibt aus dem Produkt heraus."""
    sources = sorted((BACKEND_ROOT / "src").rglob("*.py"))
    assert len(sources) > 5, len(sources)
    words = ("ask_models", "annotate", "merge.py")

    named = {path.name: word for path in sources for word in words if word in path.read_text(encoding="utf-8")}

    assert named == {}
    # Positivkontrolle: dieselbe Suche findet die Woerter dort, wo sie stehen.
    searched = ASK.read_text(encoding="utf-8") + "".join(path.name for path in SCRIPTS)
    assert [word for word in words if word not in searched] == []


# -- der trockene Durchgang und der eigene Leser -------------------------------------------------


def test_check_only_walks_the_whole_gate_without_a_key_and_without_a_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Was Plan 04-20 vor dem echten Lauf fahren kann: das Tor allein."""
    folder = tmp_path / "testset"
    texts = {f"de-hol-txt-bescheid-{number:02d}.txt": SAMPLE_TEXT for number in range(1, 4)}
    with_manifest(monkeypatch, folder, make_testset(folder, texts))
    for model in ask().MODELS:
        monkeypatch.delenv(model.key_var, raising=False)
    opener = FakeOpener()

    code = ask().main([str(folder), str(tmp_path / "runs"), "--check"], opener=opener, reader=plain_reader)

    assert code == 0
    assert opener.sent == 0
    said = capsys.readouterr().out
    assert len([line for line in said.splitlines() if line.startswith("ANNOTATE-GATE")]) == 3
    assert "ANNOTATE-CALL" not in said
    assert not (tmp_path / "runs").exists()


def test_the_own_reader_reads_a_real_docx_without_a_document_library(tmp_path: Path) -> None:
    """Positivkontrolle des mitgelieferten Lesers an einem echten Paket, mit zipfile gebaut."""
    target = tmp_path / "de-hol-docx-bescheid-01.docx"
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document xmlns:w="x"><w:p><w:r><w:t>Sehr geehrte Frau '
            "Anna Beispiel</w:t></w:r></w:p></w:document>",
        )
        archive.writestr("docProps/core.xml", "<cp:coreProperties>Geheim</cp:coreProperties>")

    text = ask().document_text(target)

    assert "Anna Beispiel" in text
    # docProps bleibt draussen, so wie bei der Positivkontrolle des Erzeugers.
    assert "Geheim" not in text
    # Und ein Format ohne mitgelieferten Leser wird benannt, nicht geraten.
    with pytest.raises(ask().Refused, match="04-20"):
        ask().document_text(tmp_path / "x.pdf")


def test_the_run_reads_only_the_holdout_part(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    folder = tmp_path / "testset"
    held = make_testset(folder, {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT, "de-dev-txt-bescheid-01.txt": SAMPLE_TEXT})
    held["files"][1]["part"] = "development"
    with_manifest(monkeypatch, folder, held)
    with_keys(monkeypatch)
    opener = FakeOpener()

    code = ask().main([str(folder), str(tmp_path / "runs"), "--max-usd=5"], opener=opener, reader=plain_reader)

    assert code == 0
    # Nur das Holdout-Dokument ging hinaus, an beide Modelle.
    assert opener.sent == len(ask().MODELS)
    sent = b"".join(sent_bodies(opener))
    assert sent.count(b"Vorgang 7/2026") == len(ask().MODELS)


# -- die Zusammenfuehrung ---------------------------------------------------------------------


@functools.cache
def fuse() -> ModuleType:
    """ci/annotate/merge.py als Modul, im Test geladen und nie beim Einsammeln."""
    spec = importlib.util.spec_from_file_location("ci_annotate_merge", MERGE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def mark(
    start: int,
    end: int,
    category: str = "PERSON",
    text: str = "Anna Beispiel",
    context: str = "Sehr geehrte Frau ",
    doc_id: str = "de-hol-docx-bescheid-01",
) -> dict[str, Any]:
    """Eine Nennung, so wie ask_models.py sie weiterreicht."""
    return {
        "doc_id": doc_id,
        "start": start,
        "end": end,
        "category": category,
        "text": text,
        "left_context": context,
    }


def two_models(first: list[dict[str, Any]], second: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    return {model.name: held for model, held in zip(ask().MODELS, (first, second), strict=True)}


def test_two_models_that_agree_make_a_gold_candidate_with_both_proofs() -> None:
    module = fuse()
    named = mark(18, 31)

    held = module.merge(two_models([named], [dict(named)]), gold=[])

    assert len(held.candidates) == 1
    assert held.candidates[0].category == "PERSON"
    assert sorted(held.candidates[0].models) == sorted(model.name for model in ask().MODELS)
    assert held.conflicts == ()


def test_only_one_model_makes_a_row_in_the_conflict_list_for_the_owner() -> None:
    module = fuse()
    named = mark(18, 31)

    held = module.merge(two_models([named], []), gold=[])

    assert held.candidates == ()
    assert len(held.conflicts) == 1
    conflict = held.conflicts[0]
    assert conflict.doc_id == "de-hol-docx-bescheid-01"
    assert conflict.category == "PERSON"
    assert conflict.left_context == "Sehr geehrte Frau "
    assert conflict.models == (ask().MODELS[0].name,)
    assert conflict.reason == "one_model"


def test_two_models_that_name_different_categories_are_a_conflict_not_a_candidate() -> None:
    module = fuse()

    held = module.merge(two_models([mark(18, 31)], [mark(18, 31, category="CITY")]), gold=[])

    assert held.candidates == ()
    assert [entry.reason for entry in held.conflicts] == ["category_differs"]
    assert sorted(held.conflicts[0].models) == sorted(model.name for model in ask().MODELS)


def test_a_span_the_construction_gold_knows_is_confirmed_and_no_new_candidate() -> None:
    module = fuse()
    named = mark(18, 31)
    gold = [{"doc_id": named["doc_id"], "start": 18, "end": 31, "category": "PERSON", "text": "Anna Beispiel"}]

    held = module.merge(two_models([named], [dict(named)]), gold=gold)

    assert held.candidates == ()
    assert len(held.confirmed) == 1
    assert held.confirmed[0].category == "PERSON"
    # Auch eine verschobene Grenze bestaetigt: Ueberlappung derselben Kategorie genuegt.
    shifted = mark(13, 31, text="Frau Anna Beispiel")
    moved = module.merge(two_models([shifted], [dict(shifted)]), gold=gold)
    assert moved.candidates == ()
    assert len(moved.confirmed) == 1


def test_a_gold_span_no_model_names_stays_gold() -> None:
    """Die Modelle sind Gegenprobe, nicht Quelle: ihr Schweigen loescht kein Gold."""
    module = fuse()
    gold = [{"doc_id": "d", "start": 5, "end": 7, "category": "PERSON", "text": "A."}]

    held = module.merge(two_models([], []), gold=gold)

    assert held.candidates == ()
    assert held.confirmed == ()
    assert held.gold_only == (("d", 5, 7, "PERSON"),)


def test_the_agreement_rate_is_reported_per_category() -> None:
    module = fuse()
    both = [mark(10 * number, 10 * number + 5, category="EMAIL", text="a@b.example") for number in range(1, 5)]
    alone = [mark(500, 505, category="PLZ", text="20095")]

    held = module.merge(two_models(both + alone, list(both)), gold=[])

    assert held.agreement["EMAIL"].named == 4
    assert held.agreement["EMAIL"].agreed == 4
    assert held.agreement["EMAIL"].rate == pytest.approx(1.0)
    assert held.agreement["PLZ"].named == 1
    assert held.agreement["PLZ"].agreed == 0
    assert held.agreement["PLZ"].rate == pytest.approx(0.0)
    # Unter dreissig Nennungen traegt eine Zelle keinen belastbaren Wert (wie metrics.py).
    assert held.agreement["EMAIL"].state == "zu_wenig"


def test_a_difficult_category_near_full_agreement_carries_a_warning() -> None:
    """Pitfall 4: zwei Modelle derselben Generation teilen ihre Schwaechen."""
    module = fuse()
    both = [mark(10 * number, 10 * number + 5) for number in range(1, 5)]
    easy = [mark(900 + number, 905 + number, category="EMAIL", text="a@b.example") for number in range(1, 5)]

    held = module.merge(two_models(both + easy, list(both) + list(easy)), gold=[])

    assert "PERSON" in module.DIFFICULT_CATEGORIES
    assert "EMAIL" not in module.DIFFICULT_CATEGORIES
    warned = [line for line in held.warnings if "PERSON" in line]
    assert len(warned) == 1
    assert "73" in warned[0], "die Warnung nennt die gemessene Spike-Zahl nicht"
    # Und die leichte Kategorie mit derselben Rate bekommt keine Warnung.
    assert [line for line in held.warnings if "EMAIL" in line] == []


def test_both_models_sharing_a_weakness_shows_up_in_the_rate(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Die Gegenkontrolle: beide uebersehen dieselben Initialen, die Rate steht trotzdem auf eins."""
    module = fuse()
    both = [mark(10 * number, 10 * number + 13) for number in range(1, 5)]
    missed = [
        {
            "doc_id": "de-hol-docx-bescheid-01",
            "start": 500 + number,
            "end": 502 + number,
            "category": "PERSON",
            "text": "A.",
        }
        for number in range(3)
    ]
    gold = [
        {
            "doc_id": entry["doc_id"],
            "start": entry["start"],
            "end": entry["end"],
            "category": "PERSON",
            "text": entry["text"],
        }
        for entry in both
    ] + missed

    held = module.merge(two_models(both, list(both)), gold=gold)

    # Volle Uebereinstimmung, und trotzdem fehlen drei Gold-Spannen: genau das Warnzeichen.
    assert held.agreement["PERSON"].rate == pytest.approx(1.0)
    assert len(held.gold_only) == 3
    assert [line for line in held.warnings if "PERSON" in line] != []
    for line in module.log_lines(held):
        print(line)
    said = capsys.readouterr().out
    assert "ANNOTATE-MERGE category=PERSON" in said
    assert "gold_only=3" in said


def test_the_log_form_carries_numbers_and_category_names_and_no_span_text() -> None:
    module = fuse()
    named = mark(18, 31)
    held = module.merge(two_models([named], []), gold=[])

    written = "\n".join(module.log_lines(held)) + json.dumps(module.log_report(held), ensure_ascii=False)

    assert "Anna Beispiel" not in written
    assert "Sehr geehrte Frau" not in written
    assert "de-hol-docx-bescheid-01" not in written
    # Positivkontrolle: dieselben Zahlen stehen darin, und die Owner-Vorlage traegt den Wortlaut.
    assert "PERSON" in written
    template = json.dumps(module.owner_template(held), ensure_ascii=False)
    assert "Anna Beispiel" in template
    assert "Sehr geehrte Frau" in template
    assert "de-hol-docx-bescheid-01" in template


def test_the_module_head_states_that_the_marks_are_never_training_data() -> None:
    text = MERGE.read_text(encoding="utf-8").lower()

    assert "trainingsdaten" in text
    assert "gegenprobe" in text
    # Und es behauptet nicht, die Nutzungsbedingungen seien in diesem Plan gelesen worden.
    assert "nicht gelesen" in text


# -- der Startweg von Plan 04-20: Tresor oeffnen, mit dem PDF-Leser fragen, Lauf versiegeln ------
#
# Der Laeufer ci/annotate/holdout_run.py ist das, was annotate.yml im einen Messschritt
# faehrt. Geprueft wird er hier an einem praeparierten Tresor (eigene Festlegung, eigenes
# Register, Wegwerfschluessel) mit dem eingesetzten Opener: kein echter Aufruf, kein echter
# Schluessel, kein echter Holdout. Den Namen der Schluesselvariable liest dieser Teil aus dem
# Tresor selbst, so wie das Pfadtor aus tests/test_holdout_seal.py es verlangt.

RUNNER: Final = ANNOTATE / "holdout_run.py"
#: Was der Laeufer in den Ausgabeordner legt, und nichts sonst.
RUNNER_OUT: Final = ("SHA256SUMS", "opening-line.jsonl", "run.sealed", "run.sha256")
#: Die Kunstwerte, die nie ausserhalb des Siegels stehen duerfen.
PREPARED_VALUES: Final = ("Anna Beispiel", "Musterweg")
RUNNER_REASON: Final = "praeparierter Lauf des Tests, kein echter Holdout"


@functools.cache
def runner() -> ModuleType:
    """ci/annotate/holdout_run.py als Modul, im Test geladen und nie beim Einsammeln."""
    spec = importlib.util.spec_from_file_location("ci_annotate_holdout_run", RUNNER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepared_pdf(text: str) -> bytes:
    """Ein kleines, gueltiges PDF mit Helvetica und einer Zeile je Textzeile, wie pdfminer es liest.

    Seit Plan 04-20 Weg C liest der Laeufer PDF mit dem Erzeuger-Leser (pdfminer), der Seiten,
    Schrift und Querverweise braucht; ein blosser Inhaltsstrom wie frueher genuegt ihm nicht.
    """
    lines = text.splitlines()
    shown = " ".join(f"({line}) Tj 0 -16 Td" for line in lines)
    stream = f"BT /F1 11 Tf 72 760 Td {shown} ET".encode("cp1252")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>"
        ),
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def prepared_docx(text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        runs = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in text.splitlines())
        archive.writestr("word/document.xml", f'<?xml version="1.0"?><w:document xmlns:w="x">{runs}</w:document>')
    return buffer.getvalue()


def prepared_documents() -> dict[str, bytes]:
    return {
        "de-hol-docx-bescheid-01.docx": prepared_docx(SAMPLE_TEXT),
        "de-hol-pdf_text-bescheid-01.pdf": prepared_pdf(SAMPLE_TEXT),
    }


def sealed_testset(vault: ModuleType, key: bytes, documents: dict[str, bytes], extra: dict[str, bytes]) -> bytes:
    """Ein versiegeltes Archiv in der Gestalt von seal_holdout.py: manifest.json, gold.jsonl, documents/."""
    gold = "".join(
        json.dumps({"type": "gold", "doc_id": name.rsplit(".", 1)[0], "text": value, "category": "PERSON"}) + "\n"
        for name in documents
        for value in PREPARED_VALUES[:1]
    )
    entries = {
        "manifest.json": json.dumps({"plan": "test", "files": sorted(documents)}).encode("utf-8"),
        "gold.jsonl": gold.encode("utf-8"),
        **{f"documents/{name}": data for name, data in documents.items()},
        **extra,
    }
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data in sorted(entries.items()):
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return vault.seal(buffer.getvalue(), key)


class EnvWatchingOpener(FakeOpener):
    """Wie FakeOpener, und merkt sich, ob der Holdout-Schluessel beim Aufruf noch in der Umgebung lag."""

    def __init__(self, key_var: str, bodies: dict[str, bytes] | None = None) -> None:
        super().__init__(bodies)
        self.key_var = key_var
        self.key_seen: list[bool] = []

    def open(self, req: urllib.request.Request, timeout: float) -> Answer:
        # Nur die bezahlten Aufrufe: der Gueltigkeitsabruf (Fix B) laeuft vor dem Oeffnen,
        # da liegt der Schluessel des Tresors noch ungelesen in der Umgebung.
        if req.get_method() != "GET":
            self.key_seen.append(self.key_var in os.environ)
        return super().open(req, timeout)


@dataclasses.dataclass
class Prepared:
    archive: Path
    register: Path
    workdir: Path
    out: Path
    key: bytes
    model_keys: tuple[str, ...]


def prepare(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    documents: dict[str, bytes] | None = None,
    extra: dict[str, bytes] | None = None,
    rows_for: dict[str, bytes] | None = None,
    model_keys: bool = True,
) -> Prepared:
    """Ein praeparierter Tresor samt Festlegung, Register, Manifest und Schluesseln."""
    module = runner()
    vault = module.vault()
    key = os.urandom(32)
    held = prepared_documents() if documents is None else documents
    sealed = sealed_testset(vault, key, held, extra or {})
    archive = tmp_path / "fetched.sealed"
    archive.write_bytes(sealed)
    pinned = tmp_path / "holdout.sha256"
    pinned.write_text(f"{vault.digest(sealed)}\n", encoding="utf-8")
    register = tmp_path / "openings.jsonl"
    register.write_text("", encoding="utf-8")
    monkeypatch.setattr(vault, "DIGEST_FILE", pinned)
    monkeypatch.setattr(vault, "OPENINGS_FILE", register)
    rows = [
        row(
            path=f"{vault.PLAIN_DIRNAME}/{name}",
            sha256=hashlib.sha256(data).hexdigest(),
            bytes=len(data),
            doc_id=name.rsplit(".", 1)[0],
            format=name.rsplit(".", 1)[-1],
        )
        for name, data in (held if rows_for is None else rows_for).items()
    ]
    manifest = tmp_path / "local_manifest.json"
    manifest.write_text(json.dumps({"files": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(module.ask(), "LOCAL_MANIFEST", manifest)
    monkeypatch.setenv(vault.KEY_VAR, key.hex())
    made: list[str] = []
    for model in module.ask().MODELS:
        if model_keys:
            value = f"not-a-real-key-{model.name}-{os.urandom(4).hex()}"
            monkeypatch.setenv(model.key_var, value)
            made.append(value)
        else:
            monkeypatch.delenv(model.key_var, raising=False)
    return Prepared(archive, register, tmp_path / "work", tmp_path / "out", key, tuple(made))


def start(prepared: Prepared, opener: Any, max_usd: str = "5") -> int:
    return runner().main(
        [
            "--archive",
            str(prepared.archive),
            "--workdir",
            str(prepared.workdir),
            "--out",
            str(prepared.out),
            "--reason",
            RUNNER_REASON,
            "--commit",
            "1" * 40,
            "--max-usd",
            max_usd,
        ],
        opener=opener,
    )


def register_lines(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def unsealed(prepared: Prepared, register: Path) -> dict[str, bytes]:
    """Der versiegelte Lauf, mit dem Tresor geoeffnet: der Weg, den Teil 2 lokal geht."""
    vault = runner().vault()
    blob = (prepared.out / "run.sealed").read_bytes()
    assert (prepared.out / "run.sha256").read_text(encoding="utf-8").strip() == vault.digest(blob)
    plain = vault.open_sealed(blob, prepared.key, vault.digest(blob), "Gegenprobe des Tests", openings_path=register)
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        return {
            member.name: held.read()
            for member in archive.getmembers()
            if (held := archive.extractfile(member)) is not None
        }


def test_the_runner_opens_once_asks_with_the_pdf_reader_and_seals_the_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    key_var = runner().vault().KEY_VAR
    opener = EnvWatchingOpener(key_var)

    code = start(prepared, opener)

    said = capsys.readouterr()
    assert code == 0, said.err
    # Zwei Dokumente, zwei Modelle, je ein Stueck: vier Aufrufe, und keiner sah den Holdout-Schluessel.
    assert opener.sent == 4
    assert opener.key_seen == [False] * 4
    # Das PDF ging mit dem PDF-Leser hinaus: seine Spannen sind gefunden, nicht abgewiesen.
    total = next(line for line in said.out.splitlines() if line.startswith("ANNOTATE-TOTAL"))
    assert "documents=2 calls=4 spans=16 contradictions=0" in total
    # Genau eine Oeffnung, und ihre Abschrift geht hinaus.
    lines = register_lines(prepared.register)
    assert len(lines) == 1
    assert register_lines(prepared.out / "opening-line.jsonl") == lines
    assert json.loads(lines[0])["reason"] == RUNNER_REASON
    assert sorted(path.name for path in prepared.out.iterdir()) == list(RUNNER_OUT)
    # Der Klartext lebt nicht weiter: kein Testsatz, kein Gold im Arbeitsordner.
    assert not (prepared.workdir / "testset").exists()
    assert list(prepared.workdir.rglob("gold.jsonl")) == []

    # Kein Schluessel in Log oder Ausgabe, kein Kunstwert ausserhalb des Siegels.
    secrets = [prepared.key.hex(), *prepared.model_keys]
    outside = said.out + said.err
    for path in prepared.out.iterdir():
        outside += path.read_bytes().decode("utf-8", errors="replace")
    assert plaintext_hits(outside, secrets) == 0
    assert plaintext_hits(outside, PREPARED_VALUES) == 0
    # Positivkontrolle der Suche auf sich selbst.
    assert plaintext_hits(outside + secrets[1], secrets) == 1

    # Gegenprobe: das Siegel geht mit dem Tresor auf und traegt den ganzen Laufordner.
    opened = unsealed(prepared, tmp_path / "local-openings.jsonl")
    names = sorted(opened)
    assert names[:2] == ["SHA256SUMS", "prompt.v1.txt"]
    assert "request.json" in names
    assert len([name for name in names if name.startswith("response.")]) == 4
    assert opened["SHA256SUMS"] == (prepared.out / "SHA256SUMS").read_bytes()
    folder = tmp_path / "unsealed"
    folder.mkdir()
    for name, data in opened.items():
        (folder / name).write_bytes(data)
    assert ask().verify_sums(folder) == []
    assert plaintext_hits(b"".join(opened.values()), PREPARED_VALUES[:1]) > 0
    for blob in opened.values():
        assert plaintext_hits(blob, secrets) == 0


def test_the_runner_weighs_the_archive_before_it_opens_anything(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    changed = bytearray(prepared.archive.read_bytes())
    changed[30] ^= 0x01
    prepared.archive.write_bytes(bytes(changed))
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    assert opener.sent == 0
    assert register_lines(prepared.register) == []
    assert not (prepared.out / "opening-line.jsonl").exists()
    assert not (prepared.out / "run.sealed").exists()


def test_without_both_model_keys_the_vault_stays_shut(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare(monkeypatch, tmp_path, model_keys=False)
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    # Ohne die Schluessel der Modelle waere die Oeffnung umsonst: sie findet gar nicht erst statt.
    assert opener.sent == 0
    assert register_lines(prepared.register) == []


@pytest.mark.parametrize("where", ["workdir", "out"])
def test_a_folder_inside_the_tree_is_refused_before_the_vault_opens(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, where: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    # Ein frischer Name je Lauf: ein Rest eines frueheren Laufs darf diese Pruefung weder
    # rot noch blind machen.
    inside = runner().REPO_ROOT / "ci" / "out" / f"annotate-test-never-written-{os.urandom(4).hex()}"
    assert not inside.exists()
    prepared = dataclasses.replace(prepared, **{where: inside})
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    assert opener.sent == 0
    assert register_lines(prepared.register) == []
    assert not inside.exists()


def test_a_document_of_the_archive_without_a_holdout_row_stops_before_any_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    held = prepared_documents()
    rows_for = dict(list(held.items())[:1])
    prepared = prepare(monkeypatch, tmp_path, documents=held, rows_for=rows_for)
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    assert opener.sent == 0
    # Geoeffnet hat der Lauf schon: die Spur geht trotzdem hinaus.
    assert len(register_lines(prepared.register)) == 1
    assert register_lines(prepared.out / "opening-line.jsonl") == register_lines(prepared.register)
    assert not (prepared.out / "run.sealed").exists()
    assert not (prepared.workdir / "testset").exists()


def test_a_holdout_row_without_its_document_in_the_archive_stops_before_any_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    held = prepared_documents()
    rows_for = {**held, "de-hol-odt-bescheid-01.odt": b"nicht im Archiv"}
    prepared = prepare(monkeypatch, tmp_path, documents=held, rows_for=rows_for)
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    assert opener.sent == 0
    assert not (prepared.out / "run.sealed").exists()


@pytest.mark.parametrize(
    "name",
    ["../escape.txt", "documents/../../escape.txt", "documents/sub/deep.pdf", "/abs.txt", "stray.txt"],
)
def test_an_archive_entry_outside_the_documents_folder_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path, extra={name: b"x"})
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    assert opener.sent == 0
    assert not (tmp_path / "escape.txt").exists()
    assert not (prepared.out / "run.sealed").exists()


def cut_bodies(kind: str, only: str) -> dict[str, bytes]:
    """Die eingefrorenen Antworten, bei genau einem Modell abgeschnitten; das andere bleibt heil."""
    made: dict[str, bytes] = {}
    for model in runner().ask().MODELS:
        raw = frozen_answers()[model.host]
        if model.kind == only and kind == "finish":
            raw = raw.replace(b'"STOP"', b'"MAX_TOKENS"').replace(
                b'"status": "completed",\n "model"', b'"status": "incomplete",\n "model"'
            )
        elif model.kind == only:
            raw = raw.replace(b'\\"truncated\\": false', b'\\"truncated\\": true')
        made[model.host] = raw
    return made


@pytest.mark.parametrize("only", ["gemini", "openai"])
@pytest.mark.parametrize("kind", ["finish", "truncated"])
def test_a_cut_answer_of_either_model_fails_the_run_and_still_hands_out_the_register_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str, only: str
) -> None:
    """Jedes Modell fuer sich: ein Sammelaufruf ueber beide verdeckte ein stummes."""
    prepared = prepare(monkeypatch, tmp_path)
    bodies = cut_bodies(kind, only)
    changed = [host for host, raw in bodies.items() if raw != frozen_answers()[host]]
    assert len(changed) == 1
    opener = FakeOpener(bodies)

    assert start(prepared, opener) == 2
    said = capsys.readouterr()
    # Gemini wird je Dokument zuerst gefragt: wird OpenAI abgeschnitten, ging Gemini schon heil durch.
    assert opener.sent == (1 if only == "gemini" else 2), "der Abbruch kam erst nach der Antwort"
    assert "ANNOTATE-RUN-FAILED exit=2" in said.out
    assert "ANNOTATE-TOTAL" not in said.out
    # Seit Fix A geht auch der gescheiterte Lauf versiegelt hinaus, samt Fehlerdatei.
    assert sorted(path.name for path in prepared.out.iterdir()) == sorted([*RUNNER_OUT, "failure.json"])
    assert len(register_lines(prepared.out / "opening-line.jsonl")) == 1
    assert not (prepared.workdir / "testset").exists()


# -- Fix A (Owner 24.12.2026): jede Antwort sofort im Laufordner, ein Abbruch laesst eine Spur --

#: Die Reihenfolge der bezahlten Aufrufe ueber die zwei Dokumente: je Dokument Gemini, dann OpenAI.
CALL_ORDER: Final = (("gemini", 1), ("openai", 1), ("gemini", 2), ("openai", 2))
FAILURE_FIELDS: Final = [
    "failed",
    "model",
    "call",
    "doc_id",
    "chunk",
    "error",
    "http_status",
    "usd_spent",
    "usd_cap",
]
HOW_ERRORS: Final = {
    "http": "HTTPError",
    "timeout": "TimeoutError",
    "incomplete": "IncompleteRead",
    "finish": "RunFailed",
    "truncated": "RunFailed",
}
#: Was der Router in der ersten echten Probe (24.12.2026, 09:42 UTC) lieferte, bevor die Verbindung
#: abbrach: 143 Bytes, dann IncompleteRead. Hier eine Kunstfolge derselben Laenge.
PARTIAL: Final = b'{"error":{"message":"upstream closed the stream","type":"kunstbeleg"}}' + b"x" * 300


class BrokenAnswer(Answer):
    """Eine Antwort, deren Lesen abbricht, wie in der ersten echten Probe."""

    def read(self, size: int | None = -1) -> bytes:
        del size
        raise http.client.IncompleteRead(self.data)


class FailAtOpener(FakeOpener):
    """Laesst genau den at-ten bezahlten Aufruf eines Modells scheitern, auf eine von vier Arten."""

    def __init__(self, only: str, at: int, how: str) -> None:
        super().__init__()
        self.only = only
        self.at = at
        self.how = how
        self.of_model = 0

    def open(self, req: urllib.request.Request, timeout: float) -> Answer:
        host = urllib.parse.urlsplit(req.get_full_url()).hostname or ""
        kind = next(model.kind for model in ask().MODELS if model.host == host)
        if req.get_method() == "GET" or kind != self.only:
            return super().open(req, timeout)
        self.of_model += 1
        if self.of_model != self.at:
            return super().open(req, timeout)
        self.asked.append(req)
        if self.how == "http":
            raise urllib.error.HTTPError(req.get_full_url(), 429, "too many requests", Message(), None)
        if self.how == "timeout":
            raise TimeoutError("the read timed out")
        if self.how == "incomplete":
            return BrokenAnswer(PARTIAL[:143], req.get_full_url())
        return Answer(cut_bodies(self.how, self.only)[host], req.get_full_url())


def expected_responses(only: str, at: int, how: str, doc_ids: tuple[str, str]) -> tuple[int, list[str]]:
    """Die globale Nummer des scheiternden Aufrufs und jede Antwortdatei, die danach im Ordner liegt."""
    by_kind = {model.kind: model for model in ask().MODELS}
    failing = CALL_ORDER.index((only, at)) + 1
    kept = CALL_ORDER[:failing] if how in ("finish", "truncated") else CALL_ORDER[: failing - 1]
    names = [ask().response_name(by_kind[kind], doc_ids[number - 1], 1) for kind, number in kept]
    return (failing, sorted(names))


@pytest.mark.parametrize("how", ["http", "timeout", "incomplete", "finish", "truncated"])
@pytest.mark.parametrize("only", ["gemini", "openai"])
@pytest.mark.parametrize("at", [1, 2])
def test_a_failed_call_keeps_every_earlier_answer_and_a_failure_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, at: int, only: str, how: str
) -> None:
    """Abbruch beim at-ten Aufruf eines Modells, je Modell und je Art einzeln."""
    doc_ids = ("de-hol-txt-bescheid-01", "de-hol-txt-bescheid-02")
    texts = {f"{doc_id}.txt": SAMPLE_TEXT for doc_id in doc_ids}
    opener = FailAtOpener(only, at, how)

    code, _ = run(monkeypatch, tmp_path, texts=texts, opener=opener)

    assert code == 2
    failing, names = expected_responses(only, at, how, doc_ids)
    assert opener.sent == failing
    folder = only_run(tmp_path / "runs")
    assert sorted(path.name for path in folder.iterdir() if path.name.startswith("response.")) == names
    assert ask().verify_sums(folder) == []
    failure = json.loads((folder / "failure.json").read_text(encoding="utf-8"))
    assert list(failure) == FAILURE_FIELDS
    model = next(entry for entry in ask().MODELS if entry.kind == only)
    assert failure["model"] == model.name
    assert failure["call"] == failing
    assert failure["doc_id"] == doc_ids[at - 1]
    assert failure["error"] == HOW_ERRORS[how]
    assert failure["http_status"] == (429 if how == "http" else None)
    # Die Fehlerdatei traegt weder einen Schluessel noch einen Kunstwert; die Suche ist kontrolliert.
    text = (folder / "failure.json").read_text(encoding="utf-8")
    secrets = [f"not-a-real-key-{entry.name}" for entry in ask().MODELS]
    assert plaintext_hits(text, [*secrets, *PREPARED_VALUES]) == 0
    assert plaintext_hits(text + secrets[0] + PREPARED_VALUES[0], [*secrets, *PREPARED_VALUES]) == 2
    # Und der Teilordner ist bis zum Aufruf davor vollstaendig: die Wiedergabe liefert dieselben
    # Spannen wie die heilen Antworten, die gescheiterte zaehlt als Fehlschlag und nie als Treffer.
    replayed = ask().replay(folder, tmp_path / "testset", plain_reader)
    assert len(replayed.spans) == 4 * (failing - 1)
    assert len(replayed.failed) == (1 if how in ("finish", "truncated") else 0)
    requested = [
        asked["response_file"]
        for document in json.loads((folder / "request.json").read_text("utf-8"))["documents"]
        for asked in document["requests"]
    ]
    assert sorted(requested) == names


@pytest.mark.parametrize("how", ["http", "timeout", "incomplete", "finish", "truncated"])
@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_the_runner_seals_a_failed_run_and_hands_out_its_failure_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], only: str, how: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    opener = FailAtOpener(only, 2, how)

    assert start(prepared, opener) == 2
    said = capsys.readouterr()
    doc_ids = ("de-hol-docx-bescheid-01", "de-hol-pdf_text-bescheid-01")
    failing, names = expected_responses(only, 2, how, doc_ids)
    assert opener.sent == failing
    assert "ANNOTATE-RUN-FAILED exit=2" in said.out
    assert sorted(path.name for path in prepared.out.iterdir()) == sorted([*RUNNER_OUT, "failure.json"])
    opened = unsealed(prepared, tmp_path / "local-openings.jsonl")
    assert sorted(name for name in opened if name.startswith("response.")) == names
    assert opened["failure.json"] == (prepared.out / "failure.json").read_bytes()
    assert opened["SHA256SUMS"] == (prepared.out / "SHA256SUMS").read_bytes()
    folder = tmp_path / "unsealed"
    folder.mkdir()
    for name, data in opened.items():
        (folder / name).write_bytes(data)
    assert ask().verify_sums(folder) == []
    # Ausserhalb des Siegels kein Schluessel und kein Kunstwert, auch nicht in der Fehlerdatei.
    secrets = [prepared.key.hex(), *prepared.model_keys]
    outside = said.out + said.err
    for path in prepared.out.iterdir():
        if path.name != "run.sealed":
            outside += path.read_text(encoding="utf-8")
    assert plaintext_hits(outside, [*secrets, *PREPARED_VALUES]) == 0
    assert plaintext_hits(outside + secrets[1], secrets) == 1


# -- Fix B (Owner 24.12.2026): beide Schluessel gueltig, BEVOR der Tresor aufgeht -------------


def test_the_key_check_asks_each_provider_once_by_get_with_the_key_only_in_the_header() -> None:
    module = ask()
    keys = {model.name: f"not-a-real-key-{model.name}" for model in module.MODELS}
    opener = FakeOpener()

    module.check_keys(keys, opener)

    assert opener.sent == 0
    assert len(opener.checked) == len(module.MODELS)
    by_kind = {model.kind: model for model in module.MODELS}
    assert by_kind["gemini"].check_url == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-pro-preview"
    )
    assert by_kind["openai"].check_url == "https://api.openai.com/v1/models/gpt-6.1-sol"
    for model, req in zip(module.MODELS, opener.checked, strict=True):
        assert req.get_method() == "GET"
        assert req.data is None
        assert req.get_full_url() == model.check_url
        assert module.host_allowed(req.get_full_url())
        url = req.get_full_url()
        assert keys[model.name] not in url
        assert "key=" not in url
        headers = {name.lower(): value for name, value in req.header_items()}
        assert headers[model.key_header.lower()] == f"{model.key_prefix}{keys[model.name]}"
    # Gemini: der Schluessel steht im Kopf x-goog-api-key, nie als Abfrageparameter.
    assert by_kind["gemini"].key_header == "x-goog-api-key"


@pytest.mark.parametrize("status", [400, 401, 403])
@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_a_refused_key_is_named_by_its_variable_and_never_shown(only: str, status: int) -> None:
    module = ask()
    keys = {model.name: f"not-a-real-key-{model.name}" for model in module.MODELS}
    model = next(entry for entry in module.MODELS if entry.kind == only)

    with pytest.raises(module.Refused) as caught:
        module.check_keys(keys, FakeOpener(refuse={model.host: status}))

    message = str(caught.value)
    assert model.key_var in message
    assert str(status) in message
    assert plaintext_hits(message, list(keys.values())) == 0


@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_a_model_the_key_cannot_reach_is_a_refusal(only: str) -> None:
    module = ask()
    keys = {model.name: f"not-a-real-key-{model.name}" for model in module.MODELS}
    model = next(entry for entry in module.MODELS if entry.kind == only)

    with pytest.raises(module.Refused, match="fehlt"):
        module.check_keys(keys, FakeOpener(refuse={model.host: 404}))

    # Und eine Antwort, die ein anderes Modell nennt, ist ebenso eine Abweisung wie ein 404.
    other = {**model_records(), model.host: model_record(dataclasses.replace(model, name="anderes-modell"))}
    with pytest.raises(module.Refused, match="fehlt"):
        module.check_keys(keys, FakeOpener(records=other))
    # Positivkontrolle: unveraendert geht derselbe Abruf durch.
    module.check_keys(keys, FakeOpener())


class RegisterWatchingOpener(FakeOpener):
    """Merkt sich bei jedem Gueltigkeitsabruf, wie viele Zeilen das Register da trug."""

    def __init__(self, register: Path, **changes: Any) -> None:
        super().__init__(**changes)
        self.register = register
        self.lines_at_check: list[int] = []

    def open(self, req: urllib.request.Request, timeout: float) -> Answer:
        if req.get_method() == "GET":
            self.lines_at_check.append(len(register_lines(self.register)))
        return super().open(req, timeout)


def test_the_runner_checks_both_keys_before_the_vault_opens(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    opener = RegisterWatchingOpener(prepared.register)

    assert start(prepared, opener) == 0
    assert opener.lines_at_check == [0, 0]
    assert opener.sent == 4
    assert len(register_lines(prepared.register)) == 1


@pytest.mark.parametrize("status", [401, 404])
@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_a_refused_key_keeps_the_vault_shut_and_leaves_no_register_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], only: str, status: int
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    host = next(model.host for model in ask().MODELS if model.kind == only)
    opener = FakeOpener(refuse={host: status})

    assert start(prepared, opener) == 2
    said = capsys.readouterr()
    assert opener.sent == 0
    assert register_lines(prepared.register) == []
    assert not prepared.out.exists()
    assert "ANNOTATE-ARCHIVE" not in said.out
    secrets = [prepared.key.hex(), *prepared.model_keys]
    assert plaintext_hits(said.out + said.err, secrets) == 0
    assert plaintext_hits(said.out + said.err + secrets[2], secrets) == 1
    assert str(status) in said.err


def test_the_runner_imports_only_the_standard_library() -> None:
    """Tresor, Lauf und PDF-Leser laedt der Laeufer ueber ihren Pfad; ein Import fehlt also nie im Bild."""
    imported: list[str] = []
    for node in ast.walk(ast.parse(RUNNER.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module.split(".")[0])

    assert sorted({name for name in imported if name not in sys.stdlib_module_names}) == []
    assert "ask_models.py" in RUNNER.read_text(encoding="utf-8")
    # Weg C (Owner 24.12.2026): ci/pdf_text.py las die PDFs des Testsatzes als Glyphensalat
    # (de-dev-pdf_text-bescheid-01: 0 von 18 Gold-Werten). Der Laeufer nimmt den Erzeuger-Leser.
    assert "pdf_text.py" not in RUNNER.read_text(encoding="utf-8")
    assert "build_testset.py" in RUNNER.read_text(encoding="utf-8")


# -- Weg C (Owner 24.12.2026): Denkstufe, Kostenbremse, eine Wiederholung bei truncated ohne Funde --
#
# Gesamtkosten der Fremdmodell-Messung hoechstens 30 $, davon 11,22 $ in Lauf 1 schon ausgegeben.
# Lauf 1 brach bei Aufruf 113 ab: Gemini meldete truncated true mit leeren Funden, und je Aufruf
# kamen rund 13.000 Ausgabe-Token statt der geschaetzten 2.000 zusammen.


def answer_with(
    model: Any, *, findings: list[Any] | None = None, truncated: bool = False, usage: Any = "keep"
) -> bytes:
    """Eine eingefrorene Antwort, abgewandelt: andere Funde, truncated, andere oder keine usage.

    usage ist (Eingabe, sichtbare Ausgabe, Denk-Token), None fuer eine Antwort ganz ohne usage.
    """
    raw = json.loads(frozen_answers()[model.host])
    held = raw["candidates"][0]["content"]["parts"] if model.kind == "gemini" else raw["output"][0]["content"]
    part = held[0]
    inner = json.loads(part["text"])
    if findings is not None:
        inner["findings"] = findings
    inner["truncated"] = truncated
    part["text"] = json.dumps(inner, ensure_ascii=False)
    if usage is None:
        raw.pop("usageMetadata", None)
        raw.pop("usage", None)
    elif usage != "keep":
        given, visible, thoughts = usage
        if model.kind == "gemini":
            raw["usageMetadata"] = {
                "promptTokenCount": given,
                "candidatesTokenCount": visible,
                "thoughtsTokenCount": thoughts,
            }
        else:
            raw["usage"] = {
                "input_tokens": given,
                "output_tokens": visible + thoughts,
                "output_tokens_details": {"reasoning_tokens": thoughts},
            }
    return json.dumps(raw, ensure_ascii=False).encode("utf-8")


class SequenceOpener(FakeOpener):
    """Antwortet je Host der Reihe nach aus einer Liste; ist sie aufgebraucht, mit der eingefrorenen Antwort."""

    def __init__(self, sequences: dict[str, list[bytes]]) -> None:
        super().__init__()
        self.sequences = {host: list(answers) for host, answers in sequences.items()}

    def open(self, req: urllib.request.Request, timeout: float) -> Answer:
        host = urllib.parse.urlsplit(req.get_full_url()).hostname or ""
        if req.get_method() != "GET" and self.sequences.get(host):
            self.asked.append(req)
            return Answer(self.sequences[host].pop(0), req.get_full_url())
        return super().open(req, timeout)


def model_of(kind: str) -> Any:
    return next(model for model in ask().MODELS if model.kind == kind)


def failure_of(tmp_path: Path) -> dict[str, Any]:
    return json.loads((only_run(tmp_path / "runs") / "failure.json").read_text(encoding="utf-8"))


#: Die Form einer Antwortzeile im Log: nur Kennungen und Zahlen.
CALL_LINE: Final = re.compile(
    r"^ANNOTATE-CALL model=\S+ doc=\S+ chunk=\d+ request_bytes=\d+ response_bytes=\d+ "
    r"finish=[A-Za-z_?]+ in=\d+ out=\d+ thoughts=\d+ usd=\d+\.\d{6} total_usd=\d+\.\d{6} ms=\d+$"
)


def test_gemini_thinks_on_the_lowest_level_the_model_allows_and_gpt_keeps_its_reasoning() -> None:
    """Denkstufe laut Anbieterdoku (gelesen am 24.12.2026): gemini-3.1-pro-preview kennt low, medium, high."""
    module = ask()
    by_kind = {model.kind: module.body(model, module.prompt_for("de"), SAMPLE_TEXT) for model in module.MODELS}

    assert module.THINKING_LEVEL == "LOW"
    assert by_kind["gemini"]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "LOW"}
    assert by_kind["gemini"]["generationConfig"]["maxOutputTokens"] == module.MAX_OUTPUT_TOKENS
    openai = by_kind["openai"]
    # GPT bleibt bei seiner Denkweise; es bekommt nur die Ausgabegrenze, die die Kostenbremse traegt.
    assert "reasoning" not in openai
    assert openai["max_output_tokens"] == module.MAX_OUTPUT_TOKENS
    held = module.request_record([], 5.0)
    assert held["max_usd"] == 5.0
    record = {entry["name"]: entry for entry in held["models"]}
    assert record["gemini-3.1-pro-preview"]["thinking_level"] == "LOW"
    assert record["gpt-6.1-sol"]["thinking_level"] is None
    for entry in held["models"]:
        assert entry["max_output_tokens"] == module.MAX_OUTPUT_TOKENS
        assert entry["price_in"] == 2.0
    assert record["gemini-3.1-pro-preview"]["price_out"] == 12.0
    assert record["gpt-6.1-sol"]["price_out"] == 10.0


def test_the_cost_of_an_answer_comes_from_its_usage_with_the_thoughts_counted_as_output() -> None:
    module = ask()
    gemini, openai = model_of("gemini"), model_of("openai")

    usage = module.usage_of(gemini, json.loads(answer_with(gemini, usage=(1000, 500, 2000))))
    assert usage == (1000, 2500, 2000)
    assert module.cost_of(gemini, usage) == pytest.approx(1000 / 1e6 * 2 + 2500 / 1e6 * 12)
    usage = module.usage_of(openai, json.loads(answer_with(openai, usage=(1000, 500, 2500))))
    assert usage == (1000, 3000, 2500)
    assert module.cost_of(openai, usage) == pytest.approx(1000 / 1e6 * 2 + 3000 / 1e6 * 10)
    # Eine Antwort ohne usage hat keine Zahl; die Bremse rechnet sie dann mit der Obergrenze.
    assert module.usage_of(gemini, json.loads(answer_with(gemini, usage=None))) is None
    assert module.usage_of(openai, {"usage": {"input_tokens": "viel"}}) is None


def test_the_bound_of_a_call_is_its_payload_as_input_and_the_whole_output_limit() -> None:
    module = ask()
    assert module.MAX_USD_CEILING == 17.5
    assert module.COST_MARGIN == 1.05
    for model in module.MODELS:
        payload = module.body_bytes(model, module.prompt_for("de"), SAMPLE_TEXT)
        raw = len(payload) / 1e6 * model.price_in + module.MAX_OUTPUT_TOKENS / 1e6 * model.price_out
        expected = raw * 1.05
        assert module.bound_of(model, payload) == pytest.approx(expected)


def test_the_brake_stops_before_the_first_call_when_one_call_could_pass_the_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    code, used = run(monkeypatch, tmp_path, max_usd="0.01")

    assert code == 2
    assert used.sent == 0
    failure = failure_of(tmp_path)
    assert failure["error"] == "CostCap"
    assert failure["call"] == 1
    assert failure["usd_spent"] == 0.0
    assert failure["usd_cap"] == 0.01
    assert ask().verify_sums(only_run(tmp_path / "runs")) == []


@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_the_brake_stops_mid_run_before_the_call_that_could_pass_the_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, only: str
) -> None:
    """Nach einer teuren Antwort reicht der Rest des Deckels nicht mehr fuer die Obergrenze des naechsten Aufrufs."""
    model = model_of(only)
    expensive = answer_with(model, usage=(0, 20_000, 0))
    opener = SequenceOpener({model.host: [expensive]})
    spent = 20_000 / 1e6 * model.price_out
    texts = {f"de-hol-txt-bescheid-0{number}.txt": SAMPLE_TEXT for number in (1, 2)}

    code, _ = run(monkeypatch, tmp_path, texts=texts, opener=opener, max_usd="0.5")

    assert code == 2
    failure = failure_of(tmp_path)
    assert failure["error"] == "CostCap"
    # Der erste Aufruf des teuren Modells ist Aufruf 1 (Gemini) oder 2 (OpenAI); der naechste wird verweigert.
    first = 1 if only == "gemini" else 2
    assert opener.sent == first
    assert failure["call"] == first + 1
    before = 0.0 if only == "gemini" else 212 / 1e6 * 2 + 118 / 1e6 * 12
    assert failure["usd_spent"] == pytest.approx((spent + before) * 1.05, abs=1e-6)
    folder = only_run(tmp_path / "runs")
    assert len([path for path in folder.iterdir() if path.name.startswith("response.")]) == first
    assert ask().verify_sums(folder) == []


def test_an_answer_that_overruns_the_cap_stops_the_run_at_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Die Obergrenze ist eine Annahme ueber die Ausgabegrenze; haelt der Anbieter sie nicht ein, haelt die Bremse."""
    gemini = model_of("gemini")
    opener = SequenceOpener({gemini.host: [answer_with(gemini, usage=(0, 60_000, 0))]})

    code, _ = run(monkeypatch, tmp_path, opener=opener, max_usd="0.5")

    assert code == 2
    assert opener.sent == 1
    failure = failure_of(tmp_path)
    assert failure["error"] == "CostCap"
    assert failure["call"] == 1
    assert failure["usd_spent"] == pytest.approx(60_000 / 1e6 * 12 * 1.05, abs=1e-6)


def test_an_answer_without_usage_is_charged_at_its_bound(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gemini = model_of("gemini")
    opener = SequenceOpener({gemini.host: [answer_with(gemini, usage=None)]})

    code, _ = run(monkeypatch, tmp_path, opener=opener)

    assert code == 0
    payload = sent_bodies(opener)[0]
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("ANNOTATE-CALL ")]
    usd = float(re.search(r" usd=(\S+)", lines[0]).group(1))  # type: ignore[union-attr]
    assert usd == pytest.approx(ask().bound_of(gemini, payload), abs=1e-6)


@pytest.mark.parametrize("cap", ["0", "-1", "abc", "17.51", "18.01", "nan", "inf", ""])
def test_a_cap_that_is_no_positive_number_up_to_eighteen_dollars_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cap: str
) -> None:
    code, used = run(monkeypatch, tmp_path, max_usd=cap)

    assert code == 2
    assert used.sent == 0
    assert not (tmp_path / "runs").exists()


def test_a_run_without_a_cap_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    folder = tmp_path / "testset"
    with_manifest(monkeypatch, folder, make_testset(folder, {"de-hol-txt-bescheid-01.txt": SAMPLE_TEXT}))
    with_keys(monkeypatch)
    opener = FakeOpener()

    assert ask().main([str(folder), str(tmp_path / "runs")], opener=opener, reader=plain_reader) == 2
    assert opener.sent == 0
    # Positivkontrolle: derselbe Lauf mit Deckel geht durch.
    assert ask().main([str(folder), str(tmp_path / "runs"), "--max-usd=17.5"], opener=opener, reader=plain_reader) == 0


def test_every_answer_line_carries_numbers_and_a_running_sum(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    texts = {f"de-hol-txt-bescheid-0{number}.txt": SAMPLE_TEXT for number in (1, 2)}

    code, _ = run(monkeypatch, tmp_path, texts=texts)

    assert code == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("ANNOTATE-CALL ")]
    assert len(lines) == 4
    assert [line for line in lines if not CALL_LINE.match(line)] == []
    totals = [float(re.search(r"total_usd=(\S+)", line).group(1)) for line in lines]  # type: ignore[union-attr]
    one_round = 212 / 1e6 * 2 + 118 / 1e6 * 12 + 212 / 1e6 * 2 + 118 / 1e6 * 10
    assert totals == sorted(totals)
    assert totals[-1] == pytest.approx(2 * one_round * 1.05, abs=1e-6)
    assert "thoughts=0" in lines[0]


@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_truncated_without_findings_is_asked_once_more_and_both_answers_stay(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], only: str
) -> None:
    model = model_of(only)
    opener = SequenceOpener({model.host: [answer_with(model, findings=[], truncated=True)]})

    code, _ = run(monkeypatch, tmp_path, opener=opener)

    said = capsys.readouterr().out
    assert code == 0, said
    assert opener.sent == 3
    folder = only_run(tmp_path / "runs")
    first = ask().response_name(model, "de-hol-txt-bescheid-01", 1)
    retry = ask().response_name(model, "de-hol-txt-bescheid-01", 1, retry=True)
    assert retry != first
    assert (folder / first).is_file()
    assert (folder / retry).is_file()
    requests = json.loads((folder / "request.json").read_text("utf-8"))["documents"][0]["requests"]
    by_file = {entry["response_file"]: entry for entry in requests}
    assert by_file[first]["superseded_by"] == retry
    assert by_file[retry]["retry_of"] == first
    assert f"ANNOTATE-RETRY model={model.name} doc=de-hol-txt-bescheid-01 chunk=1" in said
    # Die Wiederholung kostet mit: drei Antworten in der Summe, nicht zwei.
    assert len([line for line in said.splitlines() if line.startswith("ANNOTATE-CALL ")]) == 3
    # Die Wiedergabe nimmt die Wiederholung und nie die ersetzte Antwort.
    replayed = ask().replay(folder, tmp_path / "testset", plain_reader)
    assert replayed.failed == ()
    assert len(replayed.spans) == 8
    assert ask().verify_sums(folder) == []


@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_truncated_without_findings_twice_fails_the_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, only: str
) -> None:
    model = model_of(only)
    empty = answer_with(model, findings=[], truncated=True)
    opener = SequenceOpener({model.host: [empty, empty]})

    code, _ = run(monkeypatch, tmp_path, opener=opener)

    assert code == 2
    assert opener.sent == (2 if only == "gemini" else 3)
    failure = failure_of(tmp_path)
    assert failure["error"] == "TruncatedEmpty"
    assert failure["model"] == model.name
    folder = only_run(tmp_path / "runs")
    assert (folder / ask().response_name(model, "de-hol-txt-bescheid-01", 1)).is_file()
    assert (folder / ask().response_name(model, "de-hol-txt-bescheid-01", 1, retry=True)).is_file()


@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_truncated_with_findings_fails_at_once_and_is_never_asked_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, only: str
) -> None:
    model = model_of(only)
    opener = SequenceOpener({model.host: [answer_with(model, truncated=True)]})

    code, _ = run(monkeypatch, tmp_path, opener=opener)

    assert code == 2
    assert opener.sent == (1 if only == "gemini" else 2)
    assert failure_of(tmp_path)["error"] == "RunFailed"
    folder = only_run(tmp_path / "runs")
    assert [path.name for path in folder.iterdir() if ".retry." in path.name] == []


def test_the_retry_is_held_by_the_brake_as_well(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    gemini = model_of("gemini")
    costly_empty = answer_with(gemini, findings=[], truncated=True, usage=(0, 20_000, 0))
    opener = SequenceOpener({gemini.host: [costly_empty]})

    code, _ = run(monkeypatch, tmp_path, opener=opener, max_usd="0.5")

    assert code == 2
    assert opener.sent == 1
    failure = failure_of(tmp_path)
    assert failure["error"] == "CostCap"
    assert failure["call"] == 2


def test_the_runner_refuses_a_cap_above_the_ceiling_before_the_vault_opens(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start(prepared, opener, max_usd="18.5") == 2
    assert opener.sent == 0
    assert opener.checked == []
    assert register_lines(prepared.register) == []


def test_the_runner_seals_a_run_the_brake_stopped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start(prepared, opener, max_usd="0.01") == 2
    assert opener.sent == 0
    failure = json.loads((prepared.out / "failure.json").read_text(encoding="utf-8"))
    assert failure["error"] == "CostCap"
    assert (prepared.out / "run.sealed").is_file()


# -- das Lesbarkeitstor vor jeder bezahlten Anfrage (Owner 24.12.2026) -------------------------
#
# Lauf 1 schickte 60 PDF des Holdouts als Glyphensalat hinaus, weil ci/pdf_text.py die
# ToUnicode-Tabellen nicht aufloest. Das Tor misst je Dokument den Anteil Buchstaben, den
# Anteil Steuerzeichen und den Anteil Gold-Werte, die der tolerante Abgleich aus
# ci/eval/match.py im Lesertext findet, und haelt den Lauf vor dem ersten Aufruf an.

READABLE_TEXT: Final = SAMPLE_TEXT * 3


def readable_values() -> list[str]:
    return ["Anna Beispiel", "Musterweg", "20095"]


def test_a_readable_text_passes_the_gate() -> None:
    module = runner()
    measured = module.readability(READABLE_TEXT, readable_values())

    assert module.unreadable(measured) == []
    assert measured.gold == 1.0
    assert measured.control == 0.0
    assert measured.letters > module.LETTERS_MIN


def test_glyph_salad_fails_the_gate_on_every_measure() -> None:
    """Die Gestalt, die ci/pdf_text.py aus einem LibreOffice-PDF las: Steuerzeichen statt Buchstaben."""
    module = runner()
    salad = "".join(chr(1 + (index % 30)) for index in range(1300)) + "Bx" * 40

    measured = module.readability(salad, readable_values())

    assert sorted(module.unreadable(measured)) == ["control", "letters"]
    # Der Gold-Anteil allein waere hier blind: ein Steuerzeichen ist fuer match.py ein Joker und
    # passt auf jedes Zeichen. Genau so gemessen an ci/pdf_text.py ueber die 70 pdf_text-Dokumente
    # des Entwicklungsteils (Gold-Anteil 0,944 bis 1,0 bei 0,63 bis 0,78 Steuerzeichen). Darum
    # traegt das Tor den Steuerzeichen-Anteil, und darum braucht es alle drei Masse.
    assert measured.gold == 1.0


@pytest.mark.parametrize("which", ["letters", "control", "gold"])
def test_each_measure_of_the_gate_fails_on_its_own(which: str) -> None:
    module = runner()
    text, values = READABLE_TEXT, readable_values()
    if which == "letters":
        text = READABLE_TEXT + " 1234567890 ." * 400 + "".join(values)
    elif which == "control":
        text = READABLE_TEXT + "\x01" * int(len(READABLE_TEXT) * module.CONTROL_MAX * 3 + 5)
    else:
        values = [*values, "Fehlender Wert", "Nirgends Strasse", "Kein Ort Hier", "Ganz Anders"]

    assert module.unreadable(module.readability(text, values)) == [which]


def test_a_document_without_gold_cannot_prove_it_is_readable() -> None:
    module = runner()

    assert module.unreadable(module.readability(READABLE_TEXT, [])) == ["gold"]


def test_the_gate_tolerates_one_garbled_glyph_like_the_measurement() -> None:
    """Derselbe tolerante Abgleich wie die Messreihe: ein falsch gelesenes Zeichen ist kein Fehlwert."""
    module = runner()
    garbled = READABLE_TEXT.replace("Musterweg", "Musterwcg")

    assert module.readability(garbled, readable_values()).gold == 1.0


def test_the_runner_stops_before_any_call_when_a_document_is_unreadable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Im Holdout-Lauf nach dem Oeffnen (das Gold liegt im Tresor) und vor dem ersten Aufruf."""
    salad = prepared_documents()
    salad["de-hol-docx-bescheid-01.docx"] = prepared_docx("\x02\x03\x04 " * 400)
    prepared = prepare(monkeypatch, tmp_path, documents=salad)
    opener = FakeOpener()

    assert start(prepared, opener) == 2
    said = capsys.readouterr()
    assert opener.sent == 0
    assert len(register_lines(prepared.register)) == 1
    lines = [line for line in said.out.splitlines() if line.startswith("ANNOTATE-READABLE ")]
    assert len(lines) == 2
    assert "doc=de-hol-docx-bescheid-01 " in lines[0]
    assert lines[0].endswith("result=fail")
    assert lines[1].endswith("result=ok")
    # Nur Kennung und Zahlen: kein Gold-Wert im Log.
    assert plaintext_hits(said.out + said.err, PREPARED_VALUES) == 0


def test_the_runner_reads_pdf_with_the_builder_reader() -> None:
    module = runner()
    pdf = prepared_pdf(SAMPLE_TEXT)
    target = Path(__file__).resolve().parent / "out" / f"reader-{os.urandom(4).hex()}.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.write_bytes(pdf)
        text = module.read_document(target)
    finally:
        target.unlink(missing_ok=True)

    assert "Sehr geehrte Frau Anna Beispiel" in text
    assert module.builder().extracted_text.__module__ == module.builder().__name__


# -- merge.py: Gold in die Koordinaten des Lesertexts, mit dem Abgleich aus match.py -----------


def test_gold_is_relocated_into_the_reader_text_before_the_overlap_is_compared() -> None:
    module = fuse()
    find = runner().matcher().find_spans
    text = "Vorgang 7/2026\nSehr geehrte Frau Anna Beispiel, Ihr Antrag.\n"
    # Das Gold traegt die Stelle im Erzeugertext, nicht im Lesertext.
    gold = [{"doc_id": "d", "start": 0, "end": 13, "text": "Anna Beispiel", "category": "PERSON"}]

    placed, unlocatable = module.gold_in_text({"d": text}, gold, find)

    start = text.index("Anna Beispiel")
    assert [(entry["start"], entry["end"], entry["category"]) for entry in placed] == [(start, start + 13, "PERSON")]
    assert unlocatable == []
    named = [
        {
            "doc_id": "d",
            "start": start,
            "end": start + 13,
            "text": "Anna Beispiel",
            "category": "PERSON",
            "left_context": "",
        }
    ]
    # Positivkontrolle: mit den alten Offsets haette dieselbe Nennung als verfehlt gegolten.
    assert len(module.merge({"m": named}, gold).gold_only) == 1
    assert module.merge({"m": named}, placed).gold_only == ()


def test_a_gold_value_the_reader_text_does_not_carry_is_counted_and_never_invented() -> None:
    module = fuse()
    find = runner().matcher().find_spans
    gold = [
        {"doc_id": "d", "start": 0, "end": 5, "text": "Zzyzx Qwerty", "category": "PERSON"},
        {"doc_id": "d", "start": 9, "end": 14, "text": "Musterwcg", "category": "STREET"},
    ]

    placed, unlocatable = module.gold_in_text({"d": "Sehr geehrte Frau, Musterweg 3."}, gold, find)

    assert [entry["category"] for entry in placed] == ["STREET"]
    assert unlocatable == [("d", "PERSON")]


#: Ein Erzeugertext und sein Lesertext: der Leser stellt die Kopfzeile ans Ende und setzt
#: anderen Leerraum (so liest office_text ein docx: Kopfzeilen stehen in eigenen XML-Teilen).
#: Die "3" steht viermal da, nur eine davon ist die Hausnummer; "Beispiel" steht einmal
#: allein und einmal in "Anna Beispiel".
GENERATOR_TEXT: Final = "Betrifft Beispiel\nFrau Anna Beispiel\nMusterweg 3\n20095 Hamburg\nAz. 3/2026, Seite 3\n"
READER_TEXT: Final = "Frau  Anna Beispiel   Musterweg 3   20095 Hamburg   Az. 3/2026, Seite 3   Betrifft Beispiel"


def generator_gold(text: str, values: list[tuple[str, str, int]]) -> list[dict[str, Any]]:
    """Goldzeilen wie in gold.jsonl: Wert, Kategorie und Stelle im ERZEUGERtext (n-tes Vorkommen)."""
    made = []
    for value, category, nth in values:
        start = -1
        for _ in range(nth + 1):
            start = text.index(value, start + 1)
        made.append(
            {
                "type": "gold",
                "doc_id": "d",
                "start": start,
                "end": start + len(value),
                "text": value,
                "category": category,
            }
        )
    return made


def exact_find() -> Any:
    """Der Gold-Abgleich, wie der Owner ihn entschieden hat: find_spans mit max_deviations=0."""
    return functools.partial(runner().matcher().find_spans, max_deviations=0)


def test_a_short_gold_value_is_placed_only_where_its_neighbours_say_it_belongs() -> None:
    """Fehler 2 (Plan 04-20): Lauf 2 machte aus 2.160 Gold-Eintraegen 2.695 Stellen, eine "3"
    traf jede 3. Jeder Eintrag bekommt genau eine Stelle: die, auf die seine Nachbarn im
    Erzeugertext zeigen. Die Hausnummer steht hinter ihrer Strasse, nicht im Aktenzeichen."""
    module = fuse()
    gold = generator_gold(
        GENERATOR_TEXT,
        [
            ("Beispiel", "PERSON", 0),
            ("Anna Beispiel", "PERSON", 0),
            ("Musterweg", "STREET", 0),
            ("3", "HOUSE_NUMBER", 0),
            ("20095", "PLZ", 0),
            ("Hamburg", "CITY", 0),
        ],
    )
    # Die "3" des Golds steht im Erzeugertext tatsaechlich hinter der Strasse.
    assert GENERATOR_TEXT[gold[3]["start"] - len("Musterweg ") : gold[3]["end"]] == "Musterweg 3"

    placed, unlocatable = module.gold_in_text({"d": READER_TEXT}, gold, exact_find())

    assert unlocatable == []
    assert len(placed) == len(gold)
    house = [(entry["start"], entry["end"]) for entry in placed if entry["category"] == "HOUSE_NUMBER"]
    at = READER_TEXT.index("Musterweg 3") + len("Musterweg ")
    assert house == [(at, at + 1)]
    # "Beispiel" liegt an der allein stehenden Stelle, nie in "Anna Beispiel".
    alone = READER_TEXT.index("Betrifft Beispiel") + len("Betrifft ")
    persons = sorted((entry["start"], entry["text"]) for entry in placed if entry["category"] == "PERSON")
    assert persons == [(READER_TEXT.index("Anna Beispiel"), "Anna Beispiel"), (alone, "Beispiel")]
    # Jede Stelle traegt woertlich ihren Wert.
    assert all(READER_TEXT[entry["start"] : entry["end"]] == entry["text"] for entry in placed)


def test_a_gold_value_that_only_stands_glued_inside_another_number_is_unlocatable() -> None:
    """Negativkontrolle (gemessen an en-dev-pdf_scan-ratsvorlage-01: die OCR las "40" als "AO",
    die einzigen zwei "40" standen mitten in einer zerlesenen IBAN): nie eine erfundene Stelle."""
    module = fuse()
    generator = "40 Pattern Road\nIBAN IE38NYHF48125531584071\n"
    reader = "AO Pattern Road \n\nIBAN TE383NYHF48125531584071 and TE39NYHF4812553158 4071"
    gold = generator_gold(generator, [("40", "HOUSE_NUMBER", 0), ("Pattern Road", "STREET", 0)])

    placed, unlocatable = module.gold_in_text({"d": reader}, gold, exact_find())

    assert [entry["category"] for entry in placed] == ["STREET"]
    assert unlocatable == [("d", "HOUSE_NUMBER")]


def test_two_gold_entries_never_share_one_place() -> None:
    """Zwei Eintraege desselben Werts, aber der Lesertext traegt ihn nur einmal: einer bleibt offen."""
    module = fuse()
    generator = "Betrifft Beispiel\nSehr geehrte Frau Beispiel,\n"
    gold = generator_gold(generator, [("Beispiel", "PERSON", 0), ("Beispiel", "PERSON", 1)])

    placed, unlocatable = module.gold_in_text({"d": "Sehr geehrte Frau Beispiel,"}, gold, exact_find())

    assert len(placed) == 1
    assert unlocatable == [("d", "PERSON")]


def test_a_gold_name_broken_over_two_lines_is_still_placed_exactly() -> None:
    """Positivkontrolle: find_spans macht aus jedem Leerraum ein Leerzeichen, das kostet keine Abweichung."""
    module = fuse()
    gold = generator_gold("Frau Anna Beispiel,", [("Anna Beispiel", "PERSON", 0)])
    reader = "Sehr geehrte Frau Anna\nBeispiel, Ihr Antrag."

    placed, unlocatable = module.gold_in_text({"d": reader}, gold, exact_find())

    start = reader.index("Anna")
    assert [(entry["start"], entry["end"]) for entry in placed] == [(start, start + len("Anna\nBeispiel"))]
    assert unlocatable == []


def test_a_repeated_rendering_of_a_gold_value_is_confirmed_and_no_new_candidate() -> None:
    """Die Kopfzeile steht im Lesertext zweimal, im Gold einmal. Das Gold bekommt eine Stelle
    (gold_only zaehlt Eintraege, nicht Wiederholungen); nennen beide Modelle beide Kopien,
    sind beide bestaetigt, weil das Gold diesen Wert in dieser Kategorie kennt."""
    module = fuse()
    gold = generator_gold("Betrifft Beispiel\nText\n", [("Beispiel", "PERSON", 0)])
    reader = "Betrifft Beispiel\nText\nBetrifft Beispiel\n"
    placed, unlocatable = module.gold_in_text({"d": reader}, gold, exact_find())
    assert len(placed) == 1
    assert unlocatable == []
    copies = [found.start() for found in re.finditer("Beispiel", reader)]
    named = [mark(start, start + 8, text="Beispiel", context="Betrifft ", doc_id="d") for start in copies]

    held = module.merge(two_models(named, [dict(entry) for entry in named]), placed)

    assert held.candidates == ()
    assert len(held.confirmed) == 2
    assert held.gold_only == ()
    # Negativkontrolle: ein anderer Wert derselben Kategorie bleibt ein Kandidat fuer den Owner.
    other = [mark(18, 22, text="Text", context="Betrifft Beispiel\n", doc_id="d")]
    assert len(module.merge(two_models(other, [dict(other[0])]), placed).candidates) == 1


# -- die lokale Probe (Owner 24.12.2026): seit Plan 04-34 drei Arme, drei Entwicklungsdokumente ---

PROBE: Final = ANNOTATE / "probe_local.py"
SPLIT: Final = CI_ROOT / "eval" / "holdout_split.json"
#: Billig zuerst, der teuerste Arm zuletzt: reisst die Bremse, fehlt nur er (Lauf 1: rund 13.000
#: Ausgabe-Token je Aufruf bei hoher Denkstufe), und die drei anderen sind vollstaendig gemessen.
#: Der Arm ueber den Hugging-Face-Router ist seit Plan 04-34 entfernt (Owner 25.12.2026, Weg A).
ARMS: Final = ("gpt", "gemini-low", "gemini-high")
REMOVED_ARM: Final = "mistral"


@functools.cache
def probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_annotate_probe_local", PROBE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def probe_documents() -> dict[str, bytes]:
    """Die drei festen Dokumente der Probe, hier mit Kunsttext: gleiche Namen, eigener Inhalt."""
    made: dict[str, bytes] = {}
    for doc_id in probe().PROBE_DOCUMENTS:
        if "-docx-" in doc_id:
            made[f"{doc_id}.docx"] = prepared_docx(SAMPLE_TEXT)
        else:
            made[f"{doc_id}.pdf"] = prepared_pdf(SAMPLE_TEXT)
    return made


@dataclasses.dataclass
class Probe:
    testset: Path
    out: Path
    register: Path
    keys: tuple[str, ...]


def prepare_probe(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, part: str = "development", gold_values: tuple[str, ...] = ()
) -> Probe:
    module = probe()
    testset = tmp_path / "testset"
    (testset / "documents").mkdir(parents=True)
    rows = []
    gold_lines = []
    for name, data in probe_documents().items():
        (testset / "documents" / name).write_bytes(data)
        doc_id = name.rsplit(".", 1)[0]
        rows.append(
            row(
                path=f"documents/{name}",
                sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data),
                doc_id=doc_id,
                part=part,
                format=doc_id.split("-")[2],
            )
        )
        for value, category in (
            ("Anna Beispiel", "PERSON"),
            ("Musterweg", "STREET"),
            *[(v, "CITY") for v in gold_values],
        ):
            gold_lines.append(
                json.dumps(
                    {"type": "gold", "doc_id": doc_id, "start": 0, "end": 1, "text": value, "category": category}
                )
            )
    (testset / "gold.jsonl").write_text("".join(f"{line}\n" for line in gold_lines), encoding="utf-8", newline="\n")
    manifest = tmp_path / "local_manifest.json"
    manifest.write_text(json.dumps({"files": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(module.ask(), "LOCAL_MANIFEST", manifest)
    vault = module.vault()
    register = tmp_path / "openings.jsonl"
    monkeypatch.setattr(vault, "OPENINGS_FILE", register)
    monkeypatch.delenv(vault.KEY_VAR, raising=False)
    monkeypatch.delenv(vault.KEY_FILE_VAR, raising=False)
    keys: list[str] = []
    (tmp_path / "keys").mkdir()
    for model in known_models():
        monkeypatch.delenv(model.key_var, raising=False)
        value = f"not-a-real-key-{model.kind}-{os.urandom(4).hex()}"
        keys.append(value)
        target = tmp_path / "keys" / f"{model.kind}.key"
        target.write_text(f"{value}\n", encoding="utf-8")
        monkeypatch.setenv(f"{model.key_var}_FILE", str(target))
    return Probe(testset, tmp_path / "probe-out", register, tuple(keys))


def start_probe(prepared: Probe, opener: Any, max_usd: str = "1.2", arms: str | None = None) -> int:
    argv = ["--testset", str(prepared.testset), "--out", str(prepared.out), "--max-usd", max_usd]
    if arms is not None:
        argv += ["--arms", arms]
    return probe().main(argv, opener=opener)


PER_CALL: Final = {
    "gemini-high": (212 / 1e6 * 2 + 118 / 1e6 * 12) * 1.05,
    "gemini-low": (212 / 1e6 * 2 + 118 / 1e6 * 12) * 1.05,
    "gpt": (212 / 1e6 * 2 + 118 / 1e6 * 10) * 1.05,
}


def test_the_probe_asks_three_arms_and_projects_each_onto_the_holdout(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = FakeOpener()

    code = start_probe(prepared, opener)

    said = capsys.readouterr()
    assert code == 0, said.err
    # Je Anbieter ein Gueltigkeitsabruf, vor jedem bezahlten Aufruf.
    assert len(opener.checked) == 2
    assert opener.sent == 9
    assert not prepared.register.exists()
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert list(summary["arms"]) == list(ARMS)
    assert len(summary["calls"]) == 9
    assert {tuple(sorted(call)) for call in summary["calls"]} == {
        tuple(
            sorted(
                [
                    "arm",
                    "model",
                    "doc_id",
                    "chunk",
                    "finish",
                    "input_tokens",
                    "output_tokens",
                    "thoughts_tokens",
                    "usd",
                    "total_usd",
                    "ms",
                    "retry",
                ]
            )
        )
    }
    for arm, usd in PER_CALL.items():
        held = summary["arms"][arm]
        assert held["failed"] is None
        assert held["usd"] == pytest.approx(3 * usd, abs=1e-6)
        assert held["projection"]["per_document_usd"] == pytest.approx(usd, abs=1e-6)
        assert held["projection"]["usd"] == pytest.approx(120 * usd, abs=1e-4)
        assert held["projection"]["projected_documents"] == 120
        # Treffer gegen das Kunstgold, ueber match.py verortet: beide Gold-Werte je Dokument genannt.
        assert held["quality"]["PERSON"]["hit"] == held["quality"]["PERSON"]["gold"] > 0
        assert held["quality"]["STREET"]["missed"] == 0
        assert held["quality"]["PLZ"]["extra"] == 3
    assert summary["total_usd"] == pytest.approx(3 * sum(PER_CALL.values()), abs=1e-6)
    lines = said.out.splitlines()
    assert len([line for line in lines if CALL_LINE.match(line)]) == 9
    assert len([line for line in lines if line.startswith("PROBE-PROJECTION ")]) == 4
    assert [line for line in lines if line.startswith("PROBE-QUALITY ")] != []
    # Nur Zahlen und Kategorienamen: kein Fundtext, kein Gold-Wert, kein Schluessel.
    assert plaintext_hits(said.out + said.err, ["Anna Beispiel", "Musterweg"]) == 0
    outside = said.out + said.err
    for path in prepared.out.rglob("*"):
        if path.is_file():
            outside += path.read_bytes().decode("utf-8", errors="replace")
    assert plaintext_hits(outside, prepared.keys) == 0
    assert plaintext_hits(outside + prepared.keys[1], prepared.keys) == 1


def test_the_gemini_arms_differ_only_in_their_thinking_level(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 0
    gemini = [json.loads(req.data) for req in opener.asked if "generativelanguage" in req.get_full_url()]  # type: ignore[arg-type]
    assert len(gemini) == 6
    assert ["thinkingConfig" in body["generationConfig"] for body in gemini] == [True] * 3 + [False] * 3
    assert {body["generationConfig"]["thinkingConfig"]["thinkingLevel"] for body in gemini[:3]} == {"LOW"}
    # Neben den sechs Gemini-Aufrufen nur die drei an OpenAI: kein dritter Anbieter (Plan 04-34).
    hosts = {urllib.parse.urlsplit(req.get_full_url()).hostname for req in opener.asked}
    assert hosts == {model.host for model in ask().MODELS}
    assert len(opener.asked) == 9


def test_the_probe_reads_each_key_from_its_file_and_sends_it_in_the_header_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 0
    for req in [*opener.checked, *opener.asked]:
        assert plaintext_hits(req.get_full_url(), prepared.keys) == 0
        headers = " ".join(str(value) for _, value in req.header_items())
        assert plaintext_hits(headers, prepared.keys) == 1
    # Je Anbieter genau ein Gueltigkeitsabruf, an genau dessen check_url.
    assert sorted(req.get_full_url() for req in opener.checked) == sorted(model.check_url for model in ask().MODELS)


@pytest.mark.parametrize("existing", [False, True])
def test_the_probe_refuses_a_key_file_inside_the_tree(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], existing: bool
) -> None:
    """Auch eine Datei, die es im Baum gibt, wird nie als Schluessel gelesen (Mutationsprobe P2)."""
    prepared = prepare_probe(monkeypatch, tmp_path)
    if existing:
        inside = probe().REPO_ROOT / "ci" / "eval" / "holdout.sha256"
        assert inside.is_file()
    else:
        inside = probe().REPO_ROOT / "ci" / "out" / f"probe-never-written-{os.urandom(4).hex()}.key"
    variable = f"{model_of('openai').key_var}_FILE"
    monkeypatch.setenv(variable, str(inside))
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 2
    said = capsys.readouterr()
    assert variable in said.err
    assert "Baum" in said.err
    assert opener.checked == []
    assert opener.sent == 0
    assert existing or not inside.exists()


@pytest.mark.parametrize("kind", ["gemini", "openai"])
@pytest.mark.parametrize("problem", ["missing", "empty", "unset"])
def test_the_probe_names_a_missing_key_file_by_its_variable_and_never_shows_a_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], problem: str, kind: str
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    model = next(entry for entry in known_models() if entry.kind == kind)
    variable = f"{model.key_var}_FILE"
    target = tmp_path / "keys" / f"{kind}.key"
    if problem == "missing":
        target.unlink()
    elif problem == "empty":
        target.write_text("\n", encoding="utf-8")
    else:
        monkeypatch.delenv(variable)
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 2
    said = capsys.readouterr()
    assert variable in said.err
    assert opener.checked == []
    assert plaintext_hits(said.out + said.err, prepared.keys) == 0


@pytest.mark.parametrize("which", ["KEY_VAR", "KEY_FILE_VAR"])
def test_the_probe_refuses_to_run_beside_any_way_of_the_holdout_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, which: str
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    monkeypatch.setenv(getattr(probe().vault(), which), "set-by-the-test")
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 2
    assert opener.checked == []
    assert opener.sent == 0
    assert not prepared.register.exists()


def test_the_probe_refuses_an_output_folder_inside_the_tree(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    inside = probe().REPO_ROOT / "ci" / "out" / f"probe-out-never-written-{os.urandom(4).hex()}"
    opener = FakeOpener()

    assert start_probe(dataclasses.replace(prepared, out=inside), opener) == 2
    assert opener.checked == []
    assert not inside.exists()


@pytest.mark.parametrize("cap", ["1.21", "0", "abc", "nan"])
def test_the_probe_cap_is_at_most_one_dollar_twenty(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, cap: str) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start_probe(prepared, opener, max_usd=cap) == 2
    assert opener.checked == []
    assert opener.sent == 0


def test_the_probe_brake_stops_every_arm_once_the_cap_is_near(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start_probe(prepared, opener, max_usd="0.01") == 2
    assert opener.sent == 0
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert summary["arms"]["gpt"]["failed"] == "CostCap"
    assert list(summary["arms"]) == ["gpt"]


def test_a_failed_arm_does_not_hide_the_others(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    gemini = model_of("gemini")
    cut = answer_with(gemini, truncated=True)
    opener = SequenceOpener({gemini.host: [cut]})

    assert start_probe(prepared, opener) == 2
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert summary["arms"]["gemini-low"]["failed"] == "RunFailed"
    assert [summary["arms"][arm]["failed"] for arm in ARMS if arm != "gemini-low"] == [None, None]


def test_the_probe_keeps_the_truncated_rule(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    gemini = model_of("gemini")
    opener = SequenceOpener({gemini.host: [answer_with(gemini, findings=[], truncated=True)]})

    assert start_probe(prepared, opener) == 0
    assert opener.sent == 10
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert [call["retry"] for call in summary["calls"]].count(True) == 1


@pytest.mark.parametrize("host_of_kind", ["gemini", "openai"])
def test_the_probe_stops_when_a_key_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, host_of_kind: str
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    model = next(entry for entry in known_models() if entry.kind == host_of_kind)
    opener = FakeOpener(refuse={urllib.parse.urlsplit(model.check_url).hostname or "": 401})

    assert start_probe(prepared, opener) == 2
    assert opener.sent == 0


def test_the_probe_never_sends_a_document_of_the_holdout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path, part="holdout")
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 2
    assert opener.sent == 0


def test_the_probe_stops_before_any_paid_call_when_a_document_is_unreadable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path, gold_values=("Fehlort Eins", "Fehlort Zwei", "Fehlort Drei"))
    opener = FakeOpener()

    assert start_probe(prepared, opener) == 2
    assert opener.sent == 0
    # Die Gueltigkeitsabrufe kosten nichts und laufen zuerst; bezahlt wird nichts.
    assert len(opener.checked) == 3


def test_the_three_fixed_probe_documents_are_public_development_files_of_three_formats() -> None:
    """Gegen das echte Manifest und die echte Holdout-Liste, nicht gegen die Kopie der Probe."""
    rows = {str(entry["doc_id"]): entry for entry in json.loads(LOCAL_MANIFEST.read_text("utf-8"))["files"]}
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    holdout_ids = {doc_id for cell in split["cells"].values() for doc_id in cell["doc_ids"]}
    assert len(holdout_ids) == 120
    chosen = probe().PROBE_DOCUMENTS

    assert len(chosen) == 3
    assert sorted(rows[doc_id]["format"] for doc_id in chosen) == ["docx", "pdf_scan", "pdf_text"]
    for doc_id in chosen:
        held = rows[doc_id]
        assert held["part"] == "development"
        assert held["public"] is True
        assert held["personal_data"] == "none"
        assert ask().public_by_the_rule(held)
        assert doc_id not in holdout_ids
        assert str(held["path"]).startswith("documents/")


def test_the_probe_imports_only_the_standard_library_and_names_no_key_variable() -> None:
    source = PROBE.read_text(encoding="utf-8")
    imported: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module.split(".")[0])
    assert sorted({name for name in imported if name not in sys.stdlib_module_names}) == []
    for model in known_models():
        assert model.key_var not in source


def test_the_probe_relocates_gold_exactly_so_a_short_value_is_not_found_everywhere() -> None:
    """Gemessen am 24.12.2026 an den drei Probedokumenten: mit der Toleranz der Leckmessung
    (eine Abweichung bis zwoelf Zeichen) lagen 3 Hausnummern an 58 Stellen und 21 Personen an
    122. Die Probe verortet das Gold deshalb mit find_spans ohne Abweichung (Joker bleiben)."""
    texts = {"d": "Haus 3, Weg 7, Tor 9, Nr. 4"}
    gold = [{"type": "gold", "doc_id": "d", "start": 0, "end": 1, "text": "3", "category": "HOUSE_NUMBER"}]

    held = probe().quality([], texts, gold)

    assert probe().RELOCATE_DEVIATIONS == 0
    assert held["HOUSE_NUMBER"] == {"gold": 1, "hit": 0, "missed": 1, "extra": 0, "unlocatable": 0}


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_a_key_file_written_by_notepad_or_powershell_is_read_without_its_byte_order_mark(
    tmp_path: Path, encoding: str
) -> None:
    """Windows PowerShell 5.1 schreibt mit Set-Content UTF-16, der Editor oft UTF-8 mit BOM."""
    target = tmp_path / "written.key"
    target.write_text("not-a-real-key-bom\r\n", encoding=encoding)

    assert probe().key_from_file("SOME_KEY_FILE", {"SOME_KEY_FILE": str(target)}) == "not-a-real-key-bom"


def test_an_undecodable_key_file_is_refused_without_showing_a_byte(tmp_path: Path) -> None:
    target = tmp_path / "undecodable.key"
    target.write_bytes(b"\xc3\x28secret-part")

    with pytest.raises(probe().ProbeRefused) as caught:
        probe().key_from_file("SOME_KEY_FILE", {"SOME_KEY_FILE": str(target)})

    assert "SOME_KEY_FILE" in str(caught.value)
    assert "UTF" in str(caught.value)
    assert "secret-part" not in str(caught.value)
    assert "\\x" not in str(caught.value)


# -- Befund der ersten echten Probe (24.12.2026): IncompleteRead beim ersten Mistral-Aufruf -------


def test_a_broken_transfer_fails_the_run_without_a_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    opener = FailAtOpener("gemini", 1, "incomplete")

    code, _ = run(monkeypatch, tmp_path, opener=opener)

    said = capsys.readouterr()
    assert code == 2
    assert "Traceback" not in said.out + said.err
    failure = failure_of(tmp_path)
    assert failure["error"] == "IncompleteRead"
    assert failure["http_status"] is None
    # Der Rest der abgebrochenen Antwort steht nirgends im Laufordner und nirgends im Log.
    folder = only_run(tmp_path / "runs")
    written = b"".join(path.read_bytes() for path in folder.iterdir())
    assert PARTIAL[:40] not in written
    assert plaintext_hits(said.out + said.err, ["upstream closed the stream"]) == 0


@pytest.mark.parametrize("only", ["gemini", "openai"])
def test_the_runner_seals_the_part_folder_after_a_broken_transfer_at_call_n(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], only: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    opener = FailAtOpener(only, 2, "incomplete")

    assert start(prepared, opener) == 2
    said = capsys.readouterr()
    assert "Traceback" not in said.out + said.err
    # Im Holdout-Lauf nie eine Diagnosedatei: nur Siegel, Summen, Registerzeile, Fehlerdatei.
    assert sorted(path.name for path in prepared.out.iterdir()) == sorted([*RUNNER_OUT, "failure.json"])
    failure = json.loads((prepared.out / "failure.json").read_text(encoding="utf-8"))
    assert failure["error"] == "IncompleteRead"
    doc_ids = ("de-hol-docx-bescheid-01", "de-hol-pdf_text-bescheid-01")
    failing, names = expected_responses(only, 2, "incomplete", doc_ids)
    assert failure["call"] == failing
    opened = unsealed(prepared, tmp_path / "local-openings.jsonl")
    assert sorted(name for name in opened if name.startswith("response.")) == names
    assert all(PARTIAL[:40] not in data for data in opened.values())


class ProbeBrokenOpener(FakeOpener):
    """Bricht jeden bezahlten Aufruf an einen Host mit IncompleteRead ab; die anderen Hosts antworten."""

    def __init__(self, host: str) -> None:
        super().__init__()
        self.host = host

    def open(self, req: urllib.request.Request, timeout: float) -> Answer:
        host = urllib.parse.urlsplit(req.get_full_url()).hostname or ""
        if req.get_method() != "GET" and host == self.host:
            self.asked.append(req)
            return BrokenAnswer(PARTIAL, req.get_full_url())
        return super().open(req, timeout)


def test_a_broken_arm_leaves_a_short_diagnosis_and_the_other_arms_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = ProbeBrokenOpener(model_of("openai").host)

    assert start_probe(prepared, opener) == 2
    said = capsys.readouterr()
    assert "Traceback" not in said.out + said.err
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert summary["arms"]["gpt"]["failed"] == "IncompleteRead"
    assert [summary["arms"][arm]["failed"] for arm in ARMS if arm != "gpt"] == [None, None]
    assert opener.sent == 1 + 6
    diagnoses = sorted((prepared.out / "diagnosis").iterdir())
    assert [path.name for path in diagnoses] == ["gpt.call01.partial.bin"]
    assert diagnoses[0].read_bytes() == PARTIAL[:200]
    # Auf stdout steht nur, dass es sie gibt, und wie lang sie ist; nie ihr Inhalt.
    assert "upstream closed the stream" not in said.out + said.err


def test_the_probe_runs_only_the_named_arms_and_reads_only_their_keys(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    (tmp_path / "keys" / "gemini.key").unlink()
    opener = FakeOpener()

    assert start_probe(prepared, opener, arms="gpt") == 0
    assert opener.sent == 3
    assert len(opener.checked) == 1
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert list(summary["arms"]) == ["gpt"]


def test_the_cap_holds_over_every_arm_of_one_start(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ein Deckel ueber alle Arme eines Starts: der zweite Gemini-Arm findet den Rest verbraucht."""
    prepared = prepare_probe(monkeypatch, tmp_path)
    gemini = model_of("gemini")
    costly = answer_with(gemini, usage=(0, 2_000, 0))
    opener = SequenceOpener({gemini.host: [costly] * 6})
    # Je Antwort 2.000 * 12 / 1e6 * 1,05 = 0,0252 $; die Obergrenze eines Gemini-Aufrufs liegt bei 0,424 $.
    # gemini-low: 0,424, 0,449 und 0,474 passen unter 0,48; gemini-high: 0,0756 + 0,424 nicht mehr.
    assert start_probe(prepared, opener, max_usd="0.48", arms="gemini-low,gemini-high") == 2
    summary = json.loads((prepared.out / "probe.json").read_text(encoding="utf-8"))
    assert list(summary["arms"]) == ["gemini-low", "gemini-high"]
    assert summary["arms"]["gemini-low"]["failed"] is None
    assert summary["arms"]["gemini-high"]["failed"] == "CostCap"
    assert summary["total_usd"] == pytest.approx(3 * 2_000 / 1e6 * 12 * 1.05, abs=1e-6)


@pytest.mark.parametrize("arms", ["gpt,gpt", "claude", "", "gpt,,gemini-low", REMOVED_ARM, f"gpt,{REMOVED_ARM}"])
def test_an_unknown_or_repeated_arm_is_refused_before_any_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, arms: str
) -> None:
    prepared = prepare_probe(monkeypatch, tmp_path)
    opener = FakeOpener()

    assert start_probe(prepared, opener, arms=arms) == 2
    assert opener.checked == []
    assert opener.sent == 0


def test_ask_once_turns_a_broken_transfer_into_a_failed_run_that_keeps_its_rest() -> None:
    """Die Huelle ist der Vertrag: wer nur Refused faengt, faengt auch den Abbruch (Mutationsprobe T1)."""
    module = ask()

    class Broken:
        def open(self, req: urllib.request.Request, timeout: float) -> Answer:
            assert timeout > 0
            return BrokenAnswer(PARTIAL[:143], req.get_full_url())

    model = module.MODELS[0]
    with pytest.raises(module.TransferFailed) as caught:
        module.ask_once(model, "not-a-real-key", b"{}", Broken())

    assert isinstance(caught.value, module.RunFailed)
    assert caught.value.cause == "IncompleteRead"
    assert caught.value.partial == PARTIAL[:143]
    assert "upstream" not in str(caught.value)


# -- der dritte Anbieter ist entfernt (Plan 04-34, Owner 25.12.2026, Weg A) ------------------------


def test_the_probe_knows_only_the_three_arms_of_the_two_providers() -> None:
    assert [name for name, _ in probe().arms()] == list(ARMS)
    assert not hasattr(ask(), "MISTRAL")
    assert {model.kind for model in ask().MODELS} == {"gemini", "openai"}


def test_every_host_the_probe_can_reach_is_one_of_the_holdout_run() -> None:
    """Jeder Host eines Arms und jeder Gueltigkeitsabruf liegt bei den zwei Anbietern aus D-04-05."""
    allowed = ask().ALLOWED_HOSTS
    for _, model in probe().arms():
        assert model.host in allowed, model.name
        assert urllib.parse.urlsplit(model.url).hostname in allowed, model.name
        assert urllib.parse.urlsplit(model.check_url).hostname in allowed, model.name
    # Positivkontrolle: ein fremder Host faellt aus der Menge.
    assert "router.example.invalid" not in allowed


#: Der Name des entfernten Routers, zusammengesetzt, damit auch dieses Modul ihn nicht ausschreibt.
ROUTER_WORD: Final = "hugging" + "face"


def test_no_source_of_the_probe_names_the_removed_router() -> None:
    for path in (ANNOTATE / "ask_models.py", ANNOTATE / "probe_local.py"):
        source = path.read_text(encoding="utf-8")
        assert ROUTER_WORD not in source, path.name
        assert "HF_KEY" not in source, path.name
    assert not (FIXTURES / "response.mistral-large-4-1t-a52b.json").exists()
    # Positivkontrolle: die Suche sieht das Wort, wo es steht.
    assert ROUTER_WORD in "https://router." + ROUTER_WORD + ".co"
