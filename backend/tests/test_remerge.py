"""Die Neuauswertung eines eingefrorenen Laufs gegen ein neues Gold (Plan 04-27).

ci/annotate/remerge.py wertet die Antworten von Lauf 2 gegen das Gold der Form 2 aus,
ohne einen einzigen Modellaufruf. Geprueft wird hier alles an einem vorbereiteten Tresor
im tmp_path: eigener Pin fuer Archiv und Lauf, eigenes Register, ein Wegwerfschluessel ueber
die Umgebung, vorbereitete Antwortdateien im Format von ask_models.py und ein kleines Gold
der Form 2. Kein Test beruehrt den echten Holdout, den echten Lauf oder das echte Register;
die Fixture real_state haelt Register, Pin und runs.sha256 vor und nach jedem Test fest.

Den Namen der Schluesselvariable liest dieser Teil aus dem Tresor selbst, so wie das
Pfadtor aus tests/test_holdout_seal.py es verlangt. Die Marker des Leck-Zoos kommen aus
ci/zoo/classes.json zur Laufzeit; keiner steht hier als Literal.
"""

import ast
import dataclasses
import functools
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import BACKEND_ROOT, CI_ROOT, REPO_ROOT
from tests.test_canary_hygiene import plaintext_hits
from tests.test_ci_annotate import prepared_docx, prepared_pdf, row

REMERGE: Final = CI_ROOT / "annotate" / "remerge.py"
OPENINGS: Final = REPO_ROOT / ".planning" / "holdout-openings.jsonl"
PIN: Final = CI_ROOT / "eval" / "holdout.sha256"
RUNS_PIN: Final = CI_ROOT / "annotate" / "runs.sha256"
CLASSES: Final = CI_ROOT / "zoo" / "classes.json"
INDEX_MARKERS: Final = BACKEND_ROOT / "tests" / "index_markers.py"
INDEX_FIXTURES: Final = CI_ROOT / "make_index_fixtures.py"
REASON: Final = "praeparierte Neuauswertung des Tests, kein echter Lauf"
COMMIT: Final = "2" * 40
RUN_URL: Final = "https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/1"
RUN_FOLDER: Final = "2026-12-24"
#: Der Text beider Dokumente. Kunstpersonen; jede Zeile traegt einen Fall von G-4.
TEXT: Final = (
    "Vorgang 7/2026\n"
    "Sehr geehrte Frau Anna Beispiel, Ihr Antrag wird beschieden.\n"
    "Die Erstattung geht an Anna Beispiel, Musterweg 3, 20095 Hamburg.\n"
    "Mitantragsteller Omer Yilmaz, geboren am 01.02.1990.\n"
    "Steuer-ID 1234567890I.\n"
)
#: Die Kunstwerte, die nie im Log stehen duerfen.
PREPARED_VALUES: Final = ("Anna Beispiel", "Musterweg", "Omer Yilmaz", "01.02.1990")
DOCUMENTS: Final = {
    "de-hol-docx-bescheid-01.docx": ("docx", prepared_docx),
    "de-hol-pdf_text-bescheid-01.pdf": ("pdf_text", prepared_pdf),
}


@functools.cache
def remerge() -> ModuleType:
    """ci/annotate/remerge.py als Modul, im Test geladen und nie beim Einsammeln."""
    spec = importlib.util.spec_from_file_location("ci_annotate_remerge", REMERGE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot() -> dict[str, bytes]:
    return {str(path): path.read_bytes() for path in (OPENINGS, PIN, RUNS_PIN)}


@pytest.fixture(autouse=True)
def real_state() -> Any:
    """Register, Pin und runs.sha256 des Baums sind nach jedem Test Byte fuer Byte wie davor."""
    before = snapshot()
    yield
    assert snapshot() == before


def zoo_markers() -> tuple[str, list[str]]:
    held = json.loads(CLASSES.read_text(encoding="utf-8"))
    markers = sorted({value for entry in held["entries"] for value in entry.get("markers", {}).values()})
    return (str(held["canary"]), markers)


# -- der vorbereitete Tresor ------------------------------------------------------------------


def spot(text: str, value: str, nth: int = 0) -> tuple[int, int]:
    start = -1
    for _ in range(nth + 1):
        start = text.index(value, start + 1)
    return (start, start + len(value))


def gold_rows(doc_id: str, fmt: str, text: str) -> list[dict[str, Any]]:
    """Das Gold der Form 2 eines Dokuments, in den Koordinaten seines Lesertexts."""

    def mark(
        value: str,
        category: str,
        nth: int = 0,
        occurrence: int = 0,
        read: str | None = None,
        at: tuple[int, int] | None = None,
    ) -> dict[str, Any]:
        shown = value if read is None else read
        start, end = spot(text, shown, nth) if at is None else at
        return {
            "type": "gold",
            "doc_id": doc_id,
            "form": 2,
            "coords": "reader",
            "placed": True,
            "start": start,
            "end": end,
            "text": value,
            "read": shown,
            "read_deviations": 0 if read is None else 1,
            "occurrence": occurrence,
            "category": category,
            "origin": "de",
            "rule": "insert" if occurrence == 0 else "F1",
            "format": fmt,
            "language": "de",
        }

    unplaced = {**mark("Anna Beispiel", "PERSON"), "coords": "source", "placed": False, "read": "", "start": 3}
    unplaced["end"] = 16
    return [
        mark("Anna Beispiel", "PERSON"),
        mark("Anna Beispiel", "PERSON", nth=1, occurrence=1),
        mark("Musterweg", "STREET"),
        mark("3", "HOUSE_NUMBER", at=spot_after(text, "Musterweg ", "3")),
        mark("20095", "PLZ"),
        mark("Hamburg", "CITY"),
        mark("Omer Yilmaz", "PERSON"),
        mark("01.02.1990", "DATE_OF_BIRTH"),
        mark("12345678901", "TAX_ID", read="1234567890I"),
        unplaced,
    ]


def spot_after(text: str, before: str, value: str) -> tuple[int, int]:
    start = text.index(before + value) + len(before)
    return (start, start + len(value))


def zone_rows(doc_id: str, text: str) -> list[dict[str, Any]]:
    start, end = spot(text, "7/2026")
    return [
        {
            "type": "zone",
            "doc_id": doc_id,
            "form": 2,
            "coords": "reader",
            "placed": True,
            "start": start,
            "end": end,
            "read": "7/2026",
            "occurrence": 0,
            "target": "traps",
            "trap": "aktenzeichen",
        }
    ]


def finding(value: str, category: str, context: str) -> dict[str, str]:
    return {"text": value, "category": category, "left_context": context}


def findings_of(kind: str) -> list[dict[str, str]]:
    """Was die beiden vorbereiteten Modelle nennen; nur gpt nennt die zweite Person."""
    made = [
        finding("Anna Beispiel", "PERSON", "Sehr geehrte Frau "),
        finding("Musterweg", "STREET", "Anna Beispiel, "),
        finding("20095 Hamburg", "CITY", "Musterweg 3, "),
        finding("7/2026", "ID_CARD", "Vorgang "),
    ]
    if kind == "openai":
        made.append(finding("Omer Yilmaz", "PERSON", "Mitantragsteller "))
    return made


def answer(model: Any, findings: list[dict[str, str]], usage: tuple[int, int, int]) -> bytes:
    """Eine Rohantwort in der Form des Anbieters, mit usage."""
    payload = json.dumps({"truncated": False, "findings": findings}, ensure_ascii=False)
    given, out, thoughts = usage
    if model.kind == "gemini":
        held: dict[str, Any] = {
            "candidates": [{"content": {"parts": [{"text": payload}], "role": "model"}, "finishReason": "STOP"}],
            "usageMetadata": {
                "promptTokenCount": given,
                "candidatesTokenCount": out - thoughts,
                "thoughtsTokenCount": thoughts,
            },
        }
    else:
        held = {
            "status": "completed",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": payload}]}],
            "usage": {
                "input_tokens": given,
                "output_tokens": out,
                "output_tokens_details": {"reasoning_tokens": thoughts},
            },
        }
    return json.dumps(held, ensure_ascii=False, indent=1).encode("utf-8")


@dataclasses.dataclass
class Prepared:
    run_archive: Path
    holdout_archive: Path
    development_gold: Path
    register: Path
    workdir: Path
    out: Path
    key: bytes
    tmp: Path


@dataclasses.dataclass
class Material:
    """Was in die beiden Siegel geht; die Tests veraendern es vor dem Versiegeln."""

    documents: dict[str, bytes]
    gold: list[dict[str, Any]]
    responses: dict[str, bytes]
    request_documents: list[dict[str, Any]]


def material(tmp_path: Path) -> Material:
    module = remerge()
    ask = module.ask()
    documents: dict[str, bytes] = {}
    gold: list[dict[str, Any]] = []
    responses: dict[str, bytes] = {}
    request_documents: list[dict[str, Any]] = []
    probe = tmp_path / "probe"
    probe.mkdir()
    for number, (name, (fmt, make)) in enumerate(sorted(DOCUMENTS.items())):
        data = make(TEXT)
        documents[name] = data
        doc_id = name.rsplit(".", 1)[0]
        (probe / name).write_bytes(data)
        text = module.read_document(probe / name)
        gold += gold_rows(doc_id, fmt, text)
        gold += zone_rows(doc_id, text)
        asked = []
        for model in ask.MODELS:
            file_name = ask.response_name(model, doc_id, 1)
            usage = (1000 * (number + 1), 300, 100 if model.kind == "gemini" else 50)
            responses[file_name] = answer(model, findings_of(model.kind), usage)
            asked.append({"model": model.name, "chunk": 1, "body_sha256": "0" * 64, "response_file": file_name})
        request_documents.append(
            {
                "doc_id": doc_id,
                "path": f"{module.vault().PLAIN_DIRNAME}/{name}",
                "sha256": hashlib.sha256(data).hexdigest(),
                "language": "de",
                "chunks": 1,
                "requests": asked,
            }
        )
    return Material(documents, gold, responses, request_documents)


def seal_run(held: Material, key: bytes, folder: Path, after: Any = None) -> tuple[bytes, bytes]:
    """Den Laufordner wie ask_models.py schreiben und wie holdout_run.py versiegeln.

    after laeuft nach SHA256SUMS und vor dem Siegel: so entsteht ein Ordner, dessen Antworten
    nicht mehr die sind, die SHA256SUMS nennt.
    """
    module = remerge()
    ask = module.ask()
    folder.mkdir(parents=True)
    ask.write_text(folder / ask.PROMPT_NAME, ask.prompt_template())
    for name, data in held.responses.items():
        (folder / name).write_bytes(data)
    record = ask.request_record(held.request_documents, 5.0)
    ask.write_text(folder / ask.REQUEST, json.dumps(record, ensure_ascii=False, indent=1) + "\n")
    ask.write_text(folder / ask.SUMS, ask.sums_text(folder))
    if after is not None:
        after(folder)
    entries = [(path.name, path.read_bytes()) for path in sorted(folder.iterdir())]
    sealed = module.vault().seal(module.sealer().archive_bytes(entries), key)
    return (sealed, (folder / ask.SUMS).read_bytes())


def seal_holdout(held: Material, key: bytes) -> bytes:
    module = remerge()
    lines = "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in held.gold)
    entries = [
        ("manifest.json", json.dumps({"plan": "test", "part": "holdout", "files": sorted(held.documents)}).encode()),
        ("gold.jsonl", lines.encode("utf-8")),
        *[(f"documents/{name}", data) for name, data in held.documents.items()],
    ]
    return module.vault().seal(module.sealer().archive_bytes(entries), key)


def development_gold() -> bytes:
    rows = [
        {"type": "gold", "doc_id": "de-dev-docx-bescheid-01", "form": 2, "text": "Erika Muster", "read": "Erika M."},
        {"type": "zone", "doc_id": "de-dev-docx-bescheid-01", "form": 2, "read": "Az. 1/2026"},
    ]
    return "".join(json.dumps(entry) + "\n" for entry in rows).encode("utf-8")


def prepare(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    change: Any = None,
    sums_pin: str | None = None,
    after_sums: Any = None,
) -> Prepared:
    """Ein vorbereiteter Tresor samt Pins, Register, Manifest, Entwicklungsgold und Schluessel."""
    module = remerge()
    vault = module.vault()
    ask = module.ask()
    key = os.urandom(32)
    held = material(tmp_path)
    if change is not None:
        change(held)
    run_sealed, sums = seal_run(held, key, tmp_path / "frozen" / RUN_FOLDER, after_sums)
    holdout_sealed = seal_holdout(held, key)
    run_archive = tmp_path / "run.sealed"
    run_archive.write_bytes(run_sealed)
    holdout_archive = tmp_path / "holdout.sealed"
    holdout_archive.write_bytes(holdout_sealed)
    pinned = tmp_path / "holdout.sha256"
    pinned.write_text(f"{vault.digest(holdout_sealed)}\n", encoding="utf-8", newline="\n")
    runs = tmp_path / "runs.sha256"
    sums_digest = sums_pin if sums_pin is not None else hashlib.sha256(sums).hexdigest()
    runs.write_text(
        f"{vault.digest(run_sealed)}  run.sealed\n{sums_digest}  SHA256SUMS\n", encoding="utf-8", newline="\n"
    )
    register = tmp_path / "openings.jsonl"
    register.write_text("", encoding="utf-8")
    dev_gold = tmp_path / "development-gold.jsonl"
    dev_gold.write_bytes(development_gold())
    rows = [
        row(
            path=f"{vault.PLAIN_DIRNAME}/{name}",
            sha256=hashlib.sha256(data).hexdigest(),
            bytes=len(data),
            doc_id=name.rsplit(".", 1)[0],
            format=DOCUMENTS.get(name, ("docx", prepared_docx))[0],
        )
        for name, data in held.documents.items()
    ]
    manifest = tmp_path / "local_manifest.json"
    body = {"gold_file": {"path": "gold.jsonl", "sha256": hashlib.sha256(dev_gold.read_bytes()).hexdigest()}}
    manifest.write_text(json.dumps({**body, "files": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(vault, "DIGEST_FILE", pinned)
    monkeypatch.setattr(vault, "OPENINGS_FILE", register)
    monkeypatch.setattr(ask, "LOCAL_MANIFEST", manifest)
    monkeypatch.setattr(module, "RUNS_FILE", runs)
    monkeypatch.delenv(vault.KEY_FILE_VAR, raising=False)
    monkeypatch.setenv(vault.KEY_VAR, key.hex())
    for model in ask.MODELS:
        monkeypatch.delenv(model.key_var, raising=False)
    return Prepared(
        run_archive, holdout_archive, dev_gold, register, tmp_path / "work", tmp_path / "out", key, tmp_path
    )


def start(prepared: Prepared, **changes: str) -> int:
    options = {
        "--run-archive": str(prepared.run_archive),
        "--holdout-archive": str(prepared.holdout_archive),
        "--development-gold": str(prepared.development_gold),
        "--workdir": str(prepared.workdir),
        "--out": str(prepared.out),
        "--reason": REASON,
        "--commit": COMMIT,
        "--run-url": RUN_URL,
    }
    options.update({f"--{name.replace('_', '-')}": value for name, value in changes.items()})
    argv = [piece for pair in options.items() for piece in pair]
    return int(remerge().main(argv))


def register_lines(path: Path) -> list[dict[str, str]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def log_value(out: str, prefix: str, field: str) -> str:
    """Das Feld einer Logzeile, die mit prefix beginnt und dieses Feld traegt."""
    for line in out.splitlines():
        if line.startswith(prefix + " ") and f" {field}=" in f" {line}":
            return line.split(f" {field}=", 1)[1].split(" ", 1)[0]
    raise AssertionError(f"keine Zeile {prefix} mit {field}")


def report_of(prepared: Prepared) -> dict[str, Any]:
    return json.loads((prepared.out / remerge().REPORT).read_text(encoding="utf-8"))


# -- der ganze Weg -------------------------------------------------------------------------------


def test_the_remerge_weighs_opens_twice_binds_replays_and_merges_without_a_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare(monkeypatch, tmp_path)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 0, said.out + said.err
    # Genau zwei Oeffnungen, je eine Zeile: das Archiv und der Laufordner, mit Commit und Lauf.
    lines = register_lines(prepared.register)
    assert len(lines) == 2
    vault = remerge().vault()
    assert lines[0]["archive_sha256"] == vault.digest(prepared.holdout_archive.read_bytes())
    assert lines[1]["archive_sha256"] == vault.digest(prepared.run_archive.read_bytes())
    assert all(line["reason"].startswith(REASON) for line in lines)
    assert lines[0]["reason"] != lines[1]["reason"]
    assert all(line["commit"] == COMMIT and line["run_url"] == RUN_URL for line in lines)
    # Nach dem Oeffnen liegt kein Weg des Schluessels mehr in der Umgebung dieses Prozesses.
    assert vault.KEY_VAR not in os.environ
    assert vault.KEY_FILE_VAR not in os.environ
    assert register_lines(prepared.out / remerge().OPENING_LINES) == lines
    # Dokumentbindung 2 von 2, Wiedergabe ohne Fehlschlag.
    assert "REMERGE-BIND documents=2 bound=2 result=ok" in said.out
    assert log_value(said.out, "REMERGE-REPLAY", "failed") == "0"
    report = report_of(prepared)
    assert report["binding"] == {"documents": 2, "bound": 2}
    assert report["gold"] == {"rows": 20, "placed": 18, "unplaced": 2, "zones": 2}
    # Die Zusammenfuehrung aus merge.py: je Dokument drei bestaetigt, ein Kandidat, ein Widerspruch.
    assert "ANNOTATE-MERGE-TOTAL candidates=2 confirmed=6 conflicts=2 gold_only=12" in said.out
    assert report["merge"]["by_category"]["PERSON"] == {"named": 4, "agreed": 2, "rate": 0.5, "state": "zu_wenig"}
    # gold_only zaehlt auch die Stelle, die nur ein Modell nennt; G-4 zaehlt nur ohne jeden Treffer.
    assert report["gold_only"]["total"] == 12
    assert report["gold_only"]["no_model"] == 10
    assert report["gold_only"]["one_model"] == 2
    assert report["g4"]["total"] == 12
    assert report["g4"]["by_cause"] == {
        "unplaced": 2,
        "leseform": 2,
        "folgestelle": 2,
        "nachbar": 2,
        "kurz": 2,
        "sonst": 2,
    }
    assert report["g4"]["by_category"]["DATE_OF_BIRTH"] == {"sonst": 2}
    assert report["g4"]["by_category"]["PERSON"] == {"folgestelle": 2, "unplaced": 2}
    # Die Restzeilen: der Kandidat liegt auf einer Falle, der Widerspruch auf einer Gold-Stelle.
    assert report["rest"] == {"candidates": {"trap": 2}, "conflicts": {"at_gold": 2}}
    # G-5: alles gezaehlt, nichts gefunden, die Positivkontrolle hat gezaehlt.
    assert report["g5"]["control"] == {"canary": 1, "markers": 1, "result": "ok"}
    assert report["g5"]["hits"] == 0
    sources = report["g5"]["sources"]
    assert sorted(sources) == ["answers_gemini", "answers_openai", "gold_ci", "gold_development", "gold_holdout"]
    assert sources["gold_holdout"]["values"] == 38
    assert sources["gold_development"]["values"] == 2
    assert sources["gold_ci"]["values"] > 100
    assert sources["answers_gemini"]["values"] == 16
    assert sources["answers_openai"]["values"] == 20
    assert "REMERGE-G5-TOTAL hits=0 result=ok" in said.out

    # Nur Aggregate im Log und im Bericht; die Vorlage mit Wortlaut liegt nur in --out.
    vault.assert_only_aggregates(report)
    assert plaintext_hits(said.out + said.err, PREPARED_VALUES) == 0
    assert plaintext_hits(said.out + said.err + PREPARED_VALUES[2], PREPARED_VALUES) == 1
    template = prepared.out / remerge().OWNER_TEMPLATE
    raw = template.read_bytes()
    assert plaintext_hits(raw, PREPARED_VALUES) > 0
    assert log_value(said.out, "REMERGE-OUT", "owner_sha256") == hashlib.sha256(raw).hexdigest()
    report_raw = (prepared.out / remerge().REPORT).read_bytes()
    assert log_value(said.out, "REMERGE-OUT", "report_sha256") == hashlib.sha256(report_raw).hexdigest()
    held = json.loads(raw.decode("utf-8"))
    assert len(held["g4"]) == 12
    assert {entry["cause"] for entry in held["g4"]} == set(report["g4"]["by_cause"])
    assert [entry["category"] for entry in held["date_of_birth"]] == ["DATE_OF_BIRTH"] * 2
    # Kein Klartext lebt weiter: Arbeitsordner leer, kein Schluessel in Log oder Ausgabe.
    assert not any(prepared.workdir.rglob("*"))
    outside = said.out + said.err + "".join(path.read_text("utf-8") for path in prepared.out.iterdir())
    assert plaintext_hits(outside, [prepared.key.hex()]) == 0


def test_the_cost_of_the_frozen_run_comes_from_the_usage_of_each_answer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare(monkeypatch, tmp_path)

    assert start(prepared) == 0

    capsys.readouterr()
    cost = report_of(prepared)["cost"]
    ask = remerge().ask()
    by_kind = {model.kind: model for model in ask.MODELS}
    # docx ist das erste Dokument (1000 Token Eingabe), pdf_text das zweite (2000).
    gemini_docx = cost["gemini"]["docx"]
    assert gemini_docx["calls"] == 1
    assert gemini_docx["input_tokens"] == 1000
    assert gemini_docx["output_tokens"] == 300
    assert gemini_docx["thoughts_tokens"] == 100
    assert gemini_docx["usd"] == pytest.approx(ask.cost_of(by_kind["gemini"], (1000, 300, 100)), abs=1e-6)
    assert cost["openai"]["pdf_text"]["input_tokens"] == 2000
    assert cost["openai"]["pdf_text"]["thoughts_tokens"] == 50
    expected = sum(
        ask.cost_of(by_kind[kind], (given, 300, 0)) for kind in ("gemini", "openai") for given in (1000, 2000)
    )
    assert cost["total"]["usd"] == pytest.approx(expected, abs=1e-5)
    assert cost["total"]["usd_with_margin"] == pytest.approx(expected * ask.COST_MARGIN, abs=1e-5)
    assert cost["total"]["calls"] == 4
    assert cost["total"]["no_usage"] == 0


# -- kein Netz --------------------------------------------------------------------------------


def test_the_remerge_runs_through_while_every_way_to_the_network_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    ask = remerge().ask()
    called: list[str] = []

    def refuse(*_args: object, **_kwargs: object) -> Any:
        called.append("net")
        raise AssertionError("die Neuauswertung darf keinen Aufruf ausloesen")

    for name in ("ask_once", "check_access", "check_keys", "default_opener"):
        monkeypatch.setattr(ask, name, refuse)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 0, said.out + said.err
    assert called == []
    assert "REMERGE-TOTAL result=ok" in said.out


def imported_names(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute | ast.Name):
            called = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id
            if called in ("import_module", "__import__") and node.args and isinstance(node.args[0], ast.Constant):
                found.append(str(node.args[0].value).split(".")[0])
    return found


def test_the_module_imports_no_network_library_and_only_the_standard_library() -> None:
    names = imported_names(REMERGE.read_text(encoding="utf-8"))

    assert [name for name in names if name in ("urllib", "http", "socket", "ssl", "requests")] == []
    assert sorted({name for name in names if name not in sys.stdlib_module_names}) == []
    # Positivkontrolle der Suche an einer geaenderten Quelle.
    planted = imported_names(REMERGE.read_text(encoding="utf-8") + "\nimport urllib.request\n")
    assert "urllib" in planted
    assert "socket" in imported_names("import importlib\nimportlib.import_module('socket')\n")


def test_the_module_reads_the_run_over_replay_and_the_pins_over_their_files() -> None:
    source = REMERGE.read_text(encoding="utf-8")

    assert "replay(" in source
    assert "runs.sha256" in source
    assert "ask_once" not in source


def test_the_import_gate_of_the_phase_watches_the_new_module() -> None:
    from tests.test_zoo_independence import forbidden_imports, watched_files

    assert REMERGE in watched_files()
    assert forbidden_imports(REMERGE.read_text(encoding="utf-8")) == []


def test_the_module_never_spells_a_guarded_name() -> None:
    from tests.test_holdout_seal import holdout_module

    source = REMERGE.read_text(encoding="utf-8")
    assert [name for name in holdout_module().GUARDED_NAMES if name in source] == []


# -- Abweisungen vor jeder Oeffnung ---------------------------------------------------------------


@pytest.mark.parametrize("which", ["run", "holdout"])
def test_a_changed_archive_is_refused_before_a_key_is_used_and_leaves_no_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str], which: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    target = prepared.run_archive if which == "run" else prepared.holdout_archive
    changed = bytearray(target.read_bytes())
    changed[40] ^= 0x01
    target.write_bytes(bytes(changed))
    # Ohne Schluessel in der Umgebung: die Abweisung kommt trotzdem vom Gewicht, nicht vom Schluessel.
    monkeypatch.delenv(remerge().vault().KEY_VAR)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 2
    assert "pinned=differs" in said.out
    assert register_lines(prepared.register) == []
    assert not prepared.out.joinpath(remerge().REPORT).exists()


def test_a_development_gold_other_than_the_manifest_names_is_refused_before_any_opening(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    prepared.development_gold.write_bytes(development_gold() + b"\n")

    assert start(prepared) == 2

    assert "REMERGE-DEVELOPMENT-GOLD" in capsys.readouterr().out
    assert register_lines(prepared.register) == []


@pytest.mark.parametrize("folder", ["workdir", "out"])
def test_a_folder_inside_the_tree_is_refused_before_any_opening(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, folder: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path)

    assert start(prepared, **{folder: str(REPO_ROOT / "ci" / "annotate" / "out-remerge")}) == 2

    assert register_lines(prepared.register) == []
    assert not (REPO_ROOT / "ci" / "annotate" / "out-remerge").exists()


def test_a_model_key_in_the_process_is_refused_before_any_opening(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    monkeypatch.setenv(remerge().ask().MODELS[0].key_var, "not-a-real-key")

    assert start(prepared) == 2

    assert register_lines(prepared.register) == []


@pytest.mark.parametrize(
    ("name", "value"),
    [("commit", ""), ("commit", "abc"), ("run_url", ""), ("run_url", "https://example.invalid/run/1")],
)
def test_a_missing_commit_or_run_is_refused_before_any_opening(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str, value: str
) -> None:
    prepared = prepare(monkeypatch, tmp_path)

    assert start(prepared, **{name: value}) == 2

    assert register_lines(prepared.register) == []


def test_a_workdir_that_already_carries_something_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    prepared = prepare(monkeypatch, tmp_path)
    prepared.workdir.mkdir()
    (prepared.workdir / "left-over").write_text("x", encoding="utf-8")

    assert start(prepared) == 2

    assert register_lines(prepared.register) == []


# -- Abweisungen nach dem Oeffnen, vor der Zusammenfuehrung ---------------------------------------


def test_a_run_whose_sums_are_not_the_pinned_ones_ends_before_the_merge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared = prepare(monkeypatch, tmp_path, sums_pin="f" * 64)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 2
    assert "ANNOTATE-MERGE" not in said.out
    assert len(register_lines(prepared.register)) == 2
    assert not prepared.out.joinpath(remerge().REPORT).exists()
    assert not any(prepared.workdir.rglob("*"))


def test_a_run_whose_answers_were_changed_after_its_sums_ends_before_the_merge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def tamper(folder: Path) -> None:
        answer_file = sorted(folder.glob("response.*.json"))[0]
        answer_file.write_bytes(answer_file.read_bytes() + b" ")

    prepared = prepare(monkeypatch, tmp_path, after_sums=tamper)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 2
    assert "REMERGE-RUN" in said.out
    assert "sums=differs" in said.out
    # Das Ende kommt von der eigenen Pruefung, vor der Bindung, nicht erst von replay.
    assert "REMERGE-BIND" not in said.out
    assert "ANNOTATE-MERGE" not in said.out
    assert len(register_lines(prepared.register)) == 2
    assert not any(prepared.workdir.rglob("*"))


def test_a_document_whose_sha256_differs_from_the_run_ends_before_the_merge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def other_document(held: Material) -> None:
        held.request_documents[1]["sha256"] = "0" * 64

    prepared = prepare(monkeypatch, tmp_path, change=other_document)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 2
    assert "REMERGE-BIND documents=2 bound=1 result=fail" in said.out
    assert "ANNOTATE-MERGE" not in said.out
    assert "REMERGE-REPLAY" not in said.out
    assert not prepared.out.joinpath(remerge().OWNER_TEMPLATE).exists()
    assert not any(prepared.workdir.rglob("*"))


def test_a_document_of_the_archive_the_run_never_saw_ends_before_the_merge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def one_more(held: Material) -> None:
        held.documents["de-hol-docx-bescheid-02.docx"] = prepared_docx(TEXT + "Nachtrag.\n")

    prepared = prepare(monkeypatch, tmp_path, change=one_more)

    assert start(prepared) == 2

    said = capsys.readouterr()
    assert "ANNOTATE-MERGE" not in said.out


def test_a_gold_row_of_form_1_ends_before_the_merge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def old_form(held: Material) -> None:
        first = held.gold[0]
        for name in ("form", "coords", "placed", "read", "read_deviations", "occurrence"):
            first.pop(name)

    prepared = prepare(monkeypatch, tmp_path, change=old_form)

    assert start(prepared) == 2

    assert "ANNOTATE-MERGE" not in capsys.readouterr().out


# -- G-4 und G-5 im Einzelnen ------------------------------------------------------------------


def gold_entry(**changes: Any) -> dict[str, Any]:
    made: dict[str, Any] = {
        "doc_id": "d",
        "start": 10,
        "end": 20,
        "text": "Anna Muster",
        "read": "Anna Muster",
        "category": "PERSON",
        "occurrence": 0,
        "coords": "reader",
    }
    made.update(changes)
    return made


@pytest.mark.parametrize(
    ("entry", "placed", "spans", "cause"),
    [
        (gold_entry(), False, [], "unplaced"),
        (gold_entry(read="Anna Mustor", occurrence=2), True, [], "leseform"),
        (gold_entry(occurrence=1), True, [("d", 0, 12, "STREET")], "folgestelle"),
        (gold_entry(), True, [("d", 15, 30, "STREET")], "nachbar"),
        (gold_entry(text="3", read="3", end=11), True, [("d", 30, 40, "STREET")], "kurz"),
        (gold_entry(), True, [("e", 10, 20, "PERSON"), ("d", 20, 30, "STREET")], "sonst"),
    ],
)
def test_every_gold_span_without_a_hit_gets_exactly_one_cause_in_order(
    entry: dict[str, Any], placed: bool, spans: list[tuple[str, int, int, str]], cause: str
) -> None:
    assert remerge().cause_of(entry, placed, spans) == cause


def test_a_hit_of_the_same_category_takes_the_span_out_of_g4() -> None:
    module = remerge()
    entry = gold_entry()

    assert module.hit_by(entry, [("d", 15, 16, "PERSON")]) is True
    assert module.hit_by(entry, [("d", 15, 16, "STREET")]) is False
    assert module.hit_by(entry, [("d", 20, 30, "PERSON")]) is False
    assert module.hit_by(entry, [("e", 10, 20, "PERSON")]) is False


@pytest.mark.parametrize(
    ("text", "start", "end", "kind"),
    [
        ("Anna Muster", 10, 21, "at_gold"),
        ("Az. 1/2026", 50, 60, "trap"),
        ("Anna Muster", 100, 111, "gold_value"),
        ("Muster", 200, 206, "gold_part"),
        ("Hafenamt", 300, 308, "other"),
    ],
)
def test_the_rest_rows_are_sorted_by_what_they_touch(text: str, start: int, end: int, kind: str) -> None:
    module = remerge()
    gold = [gold_entry(end=21)]
    zones = [{"doc_id": "d", "start": 50, "end": 60}]

    assert module.rest_kind("d", start, end, text, gold, zones) == kind


def test_g5_counts_an_injected_marker_in_an_answer_and_in_the_gold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Positivkontrolle von G-5 am ganzen Weg: ein Marker im linken Kontext einer Antwort und
    einer in der Lesart einer Goldzeile werden gezaehlt, und der Lauf endet mit Exit 2."""
    canary, markers = zoo_markers()
    ask = remerge().ask()

    def inject(held: Material) -> None:
        name = ask.response_name(ask.MODELS[1], "de-hol-docx-bescheid-01", 1)
        raw = json.loads(held.responses[name])
        payload = json.loads(raw["output"][0]["content"][0]["text"])
        payload["findings"][0]["left_context"] = f"vor {markers[0]} "
        raw["output"][0]["content"][0]["text"] = json.dumps(payload)
        held.responses[name] = json.dumps(raw).encode("utf-8")
        next(entry for entry in held.gold if not entry.get("placed", True))["read"] = f"{canary}x"

    prepared = prepare(monkeypatch, tmp_path, change=inject)

    code = start(prepared)

    said = capsys.readouterr()
    assert code == 2
    report = report_of(prepared)
    sources = report["g5"]["sources"]
    assert sources["answers_openai"]["canary"] == 1
    assert sources["answers_openai"]["markers"] == 1
    assert sources["answers_gemini"]["canary"] == 0
    assert sources["gold_holdout"]["canary"] == 1
    assert sources["gold_holdout"]["markers"] == 0
    assert report["g5"]["hits"] == 2
    assert "REMERGE-G5-TOTAL hits=2 result=fail" in said.out
    # Auch dann steht kein Marker im Klartext im Log: nur Zaehlungen.
    assert plaintext_hits(said.out + said.err, [canary]) == 0
    assert plaintext_hits(said.out + canary, [canary]) == 1


def test_g5_counts_a_marker_in_the_gold_of_the_ci_corpus(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    module = remerge()
    _, markers = zoo_markers()
    held = json.loads(module.CI_CORPUS.read_text(encoding="utf-8"))
    held["files"][0]["gold"][0]["read"] = markers[-1]
    planted = tmp_path / "ci_corpus.json"
    planted.write_text(json.dumps(held), encoding="utf-8", newline="\n")
    monkeypatch.setattr(module, "CI_CORPUS", planted)

    counted = module.count_needles(module.ci_gold_values(), *module.needles())

    assert counted["canary"] == 1
    assert counted["markers"] == 1


def test_the_canary_of_the_zoo_is_the_prefix_of_both_marker_tables() -> None:
    """ci/zoo/classes.json, backend/tests/index_markers.py und ci/make_index_fixtures.py: ein Praefix."""

    def literal(path: Path) -> str:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.AnnAssign | ast.Assign):
                targets = [node.target] if isinstance(node, ast.AnnAssign) else node.targets
                if any(isinstance(target, ast.Name) and target.id == "CANARY" for target in targets):
                    assert isinstance(node.value, ast.Constant)
                    return str(node.value.value)
        raise AssertionError(f"{path.name} traegt kein CANARY")

    canary, markers = zoo_markers()
    assert literal(INDEX_MARKERS) == canary
    assert literal(INDEX_FIXTURES) == canary
    assert remerge().needles()[0] == canary
    assert markers
    assert all(marker.startswith(canary) for marker in markers)
