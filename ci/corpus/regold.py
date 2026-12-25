"""Der Gold-Nachzug ohne Neubau: Goldzeilen der Form 2 fuer schon gebaute Dateien (Plan 04-24).

usage: python -I ci/corpus/regold.py --part development|ci|holdout [--testset PATH] [--out PATH]
       [--count-only] [--reason TEXT]

**Warum ohne Neubau.** Die Antworten der Fremdmodelle aus Lauf 2 (Plan 04-20) gelten fuer
genau diese Dateien. Ein neuer Bau zoege andere Dateien, und jede Antwort waere verfallen.
Dieses Werkzeug baut deshalb keine Datei, sondern rechnet je Manifestzeile den Entwurf
nach, haelt ihn gegen das, was es schon gibt, und liest die vorhandene Datei:

1. Der Entwurf entsteht mit denselben Zutaten wie beim Bau (build_testset.draft): Struktur
   aus structures(), Sperrliste aus blocklist(source_texts()), salt aus attempts minus 1;
   beim Teil ci wie build_ci_corpus.py (selbstverfasste Struktur, leere Sperrliste, salt 0).
2. Die Goldzeilen der alten Form (build_testset._gold_lines) muessen Byte fuer Byte den
   Zeilen der vorhandenen Golddatei gleichen, beim Teil ci den Gold- und Fallenfeldern von
   ci/corpus/ci_corpus.json. Weicht eine Zeile ab, ist es nicht derselbe Entwurf, und der Lauf
   bricht ab: er nennt Dokument und Fingerabdruck der Zeile, nie den Wert.
3. Der sha256 jeder Datei muss vor dem Lesen und nach dem ganzen Lauf dem Manifest gleichen.
4. Erst dann wird die Datei mit build_testset.extracted_text gelesen und reader_marks
   rechnet die Zeilen der Form 2; es gibt einen Regelsatz, und der steht im Erzeuger.

Geschrieben wird hoechstens --out, und nur ausserhalb des Baums. Kein Dokument, keine
Golddatei und kein Manifest wird je geschrieben; beim Teil ci gehoeren die neuen Gold-Arrays
in ci/corpus/ci_corpus.json erst zu Plan 04-25.

**Der Holdout.** --part holdout verlangt --reason und haengt VOR dem ersten Lesen einer
Holdout-Datei genau eine Zeile an das Oeffnungsregister (ci/eval/holdout.py,
append_opening_record). In Plan 04-24 laeuft dieser Teil nur in Tests gegen einen
vorbereiteten Testsatz mit eigenem Register.

Zeilen im Lauf-Log, nur Kennungen und Zahlen (T-04-65):

    REGOLD-DOC id=<id> v1=<n> v2=<n> copies=<n> short_unmarked=<n> unplaced=<n> result=<w>
    REGOLD-TOTAL part=<p> documents=<n> old_equal=<n>/<n> sha256_equal=<n>/<n> lines_v2=<n>
    REGOLD-AGGREGATE <json, nur Zahlen und Kategorienamen>

Exit 2 fuer falsche Argumente, eine Ausgabe im Baum, eine abweichende alte Form, eine Datei
aus einem anderen Bau oder eine fehlende Datei. Sonst 0.
"""

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parent.parent
BUILDER: Final = HERE / "build_testset.py"
SEAL: Final = REPO_ROOT / "ci" / "eval" / "seal_holdout.py"
VAULT: Final = REPO_ROOT / "ci" / "eval" / "holdout.py"
CI_MANIFEST: Final = HERE / "ci_corpus.json"
CI_FOLDER: Final = HERE / "ci_corpus"
PARTS: Final = ("development", "ci", "holdout")
CHUNK: Final = 1 << 20
#: Die Felder der alten Form, die ci_corpus.json je Gold-Eintrag und je Falle traegt.
CI_GOLD_FIELDS: Final = ("start", "end", "text", "category", "origin")
CI_TRAP_FIELDS: Final = ("start", "end", "target", "trap")


class Refused(Exception):
    """Ein Grund, den Nachzug nicht zu Ende zu fuehren; er nennt nie einen Wert."""


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise Refused(f"{path.name} liess sich nicht laden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@cache
def builder() -> ModuleType:
    return _load("regold_build_testset", BUILDER)


@cache
def seal() -> ModuleType:
    return _load("regold_seal_holdout", SEAL)


@cache
def vault() -> ModuleType:
    return _load("regold_holdout", VAULT)


@dataclass(frozen=True, slots=True)
class Source:
    """Was ein Teil fuer den Nachzug hergibt: Manifestzeilen, alte Zeilen je Dokument, Ablage."""

    rows: tuple[dict[str, Any], ...]
    old: dict[str, list[str]]
    locate: Callable[[Mapping[str, Any]], Path]
    #: Projektion der alten Form, die gegen old gehalten wird (Golddatei oder ci_corpus.json).
    project: Callable[[list[str]], list[str]]


def _same(lines: list[str]) -> list[str]:
    return lines


def _ci_projection(lines: list[str]) -> list[str]:
    """Die alte Form, wie ci_corpus.json sie traegt: nur die Felder, die dort stehen."""
    made: list[str] = []
    for line in lines:
        held = json.loads(line)
        fields = CI_GOLD_FIELDS if held["type"] == "gold" else CI_TRAP_FIELDS
        made.append(json.dumps({key: held[key] for key in fields}, ensure_ascii=False))
    return made


def _ci_lines(row: Mapping[str, Any]) -> list[str]:
    """Die alte Form einer Datei, wie ci_corpus.json sie fuehrt: Gold, dann Fallen."""
    gold = [{key: entry[key] for key in CI_GOLD_FIELDS} for entry in row["gold"]]
    traps = [{key: entry[key] for key in CI_TRAP_FIELDS} for entry in row["traps"]]
    return [json.dumps(entry, ensure_ascii=False) for entry in [*gold, *traps]]


def ci_source(manifest: Path, folder: Path) -> Source:
    held = json.loads(manifest.read_text(encoding="utf-8"))
    rows = tuple(held["files"])
    old = {str(row["doc_id"]): _ci_lines(row) for row in rows}
    return Source(rows=rows, old=old, locate=lambda row: folder / str(row["name"]), project=_ci_projection)


def _lines_by_doc(lines: Sequence[str], wanted: set[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for line in lines:
        if not line.strip():
            continue
        doc_id = str(json.loads(line)["doc_id"])
        if doc_id in wanted:
            found.setdefault(doc_id, []).append(line)
    return found


def testset_source(part: str, testset: Path, manifest: Path) -> Source:
    """Entwicklungsteil oder Holdout: Zeilen aus dem Erzeugermanifest, Gold neben den Dateien.

    Der Entwicklungsteil liest nur gold.jsonl und documents/, nie die Ablage des Holdouts.
    Der Holdout liest erst, nachdem main() die Registerzeile geschrieben hat.
    """
    held = json.loads(manifest.read_text(encoding="utf-8"))
    rows = tuple(row for row in held["files"] if row["part"] == part)
    wanted = {str(row["doc_id"]) for row in rows}
    module = builder()
    if part == "holdout":
        lines = seal().gold_lines(testset)
        return Source(
            rows=rows,
            old=_lines_by_doc(lines, wanted),
            locate=lambda row: seal().locate(testset, str(row["name"])),
            project=_same,
        )
    gold = testset / module.GOLD
    lines = gold.read_text(encoding="utf-8").splitlines() if gold.is_file() else []
    folder = testset / module.DOCUMENTS
    return Source(
        rows=rows, old=_lines_by_doc(lines, wanted), locate=lambda row: folder / str(row["name"]), project=_same
    )


def ci_draft(row: Mapping[str, Any]) -> Any:
    """Der Entwurf einer CI-Datei, wie build_ci_corpus.py ihn baut."""
    module = builder()
    structure = module.self_written_structure(str(row["doctype"]), str(row["language"]))
    return module.draft(
        str(row["doc_id"]),
        str(row["doctype"]),
        str(row["format"]),
        "ci",
        structure,
        frozenset(),
        0,
        str(row["language"]),
    )


def testset_drafts(corpus: Path) -> Callable[[Mapping[str, Any]], Any]:
    """Der Entwurf einer Testsatz-Datei mit denselben Zutaten wie build_testset.build()."""
    module = builder()
    plans: dict[str, tuple[dict[str, list[Any]], frozenset[str], dict[str, Any]]] = {}

    def made(row: Mapping[str, Any]) -> Any:
        language = str(row["language"])
        if language not in plans:
            plan = module.structures(corpus, language)
            blocked = module.synth().blocklist(module.source_texts(corpus, language), language)
            plans[language] = (plan, blocked, {job.doc_id: job for job in module.jobs(language)})
        plan, blocked, jobs = plans[language]
        job = jobs.get(str(row["doc_id"]))
        if job is None:
            raise Refused(f"{row['doc_id']}: keine Zelle von sampling.json traegt diese Kennung")
        held = plan[job.doctype]
        structure = held[(job.ordinal - 1) % len(held)]
        if structure.source_id != row["source_id"]:
            raise Refused(f"{row['doc_id']}: die Struktur stammt aus einer anderen Quelle als beim Bau")
        salt = int(row.get("attempts", 1)) - 1
        return module.draft(job.doc_id, job.doctype, job.fmt, job.part, structure, blocked, salt, language)

    return made


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _check_files(source: Source) -> int:
    """Jede Datei liegt da und stammt aus dem Bau des Manifests; sonst bricht der Lauf ab."""
    for row in source.rows:
        path = source.locate(row)
        if not path.is_file():
            raise Refused(f"{row['doc_id']}: die Datei liegt nicht im Testsatz")
        if sha256_of(path) != str(row["sha256"]):
            raise Refused(f"{row['doc_id']}: der sha256 der Datei weicht vom Manifest ab")
    return len(source.rows)


def _bump(table: dict[str, Any], *keys: str) -> None:
    """Eine Zaehlung in einer geschachtelten Tafel um eins erhoehen."""
    for key in keys[:-1]:
        table = table.setdefault(key, {})
    table[keys[-1]] = table.get(keys[-1], 0) + 1


def renew(
    source: Source, draft_of: Callable[[Mapping[str, Any]], Any], emit: Callable[[str], None]
) -> tuple[list[str], dict[str, Any]]:
    """Je Dokument: Entwurf nachrechnen, alte Form halten, Datei lesen, Zeilen der Form 2."""
    module = builder()
    fingerprint = module.match().fingerprint
    lines: list[str] = []
    aggregate: dict[str, Any] = {
        "documents": 0,
        "old_lines": 0,
        "old_equal": 0,
        "lines_v2": 0,
        "insertions_placed": 0,
        "insertions_unplaced": 0,
        "zones_placed": 0,
        "zones_unplaced": 0,
        "by_rule": {},
        "wrapped": {},
        "short_unmarked": {},
        "unplaced": {},
    }
    for row in source.rows:
        doc_id = str(row["doc_id"])
        made = draft_of(row)
        produced = source.project(module._gold_lines(made))
        held = source.old.get(doc_id, [])
        if produced != held:
            first = next(
                (index for index, pair in enumerate(zip(produced, held, strict=False)) if pair[0] != pair[1]),
                min(len(produced), len(held)),
            )
            line = produced[first] if first < len(produced) else ""
            raise Refused(
                f"{doc_id}: die alte Form weicht ab, Zeile {first} fingerprint={fingerprint(line)}, "
                f"{len(produced)} Zeilen statt {len(held)}"
            )
        fmt = str(row["format"])
        text = module.extracted_text(source.locate(row), fmt)
        located = module.reader_marks(made, text)
        lines += module._gold_lines_v2(made, located)
        _count(aggregate, located, fmt, len(produced))
        unplaced = sum(1 for mark in located.gold if not mark.placed)
        copies = sum(1 for mark in located.gold if mark.occurrence > 0)
        emit(
            f"REGOLD-DOC id={doc_id} v1={len(made.gold)} v2={len(located.gold)} copies={copies} "
            f"short_unmarked={len(located.short_unmarked)} unplaced={unplaced} result=ok"
        )
    return lines, aggregate


def _count(aggregate: dict[str, Any], located: Any, fmt: str, old_lines: int) -> None:
    aggregate["documents"] += 1
    aggregate["old_lines"] += old_lines
    aggregate["old_equal"] += 1
    aggregate["lines_v2"] += len(located.gold)
    for mark in located.gold:
        if mark.occurrence == 0:
            aggregate["insertions_placed" if mark.placed else "insertions_unplaced"] += 1
        if mark.placed:
            _bump(aggregate["by_rule"], mark.rule, fmt, mark.category)
            if mark.wrapped:
                _bump(aggregate["wrapped"], fmt, mark.category)
        else:
            _bump(aggregate["unplaced"], mark.cause or "fehlt", fmt, mark.category)
    for mark in located.zones:
        aggregate["zones_placed" if mark.placed else "zones_unplaced"] += 1
    for category in located.short_unmarked:
        _bump(aggregate["short_unmarked"], fmt, category)


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Goldzeilen der Form 2 ohne Neubau (Plan 04-24).")
    parser.add_argument("--part", choices=PARTS, required=True)
    parser.add_argument(
        "--testset", type=Path, default=None, help="Testsatz ausserhalb des Baums, beim Teil ci der Ordner"
    )
    parser.add_argument("--out", type=Path, default=None, help="Zeilen der Form 2, nur ausserhalb des Baums")
    parser.add_argument("--count-only", action="store_true", help="nur zaehlen, nichts schreiben")
    parser.add_argument("--reason", default="", help="Grund der Oeffnung, Pflicht beim Teil holdout")
    return parser.parse_args(list(argv))


def _default_testset() -> Path:
    module = builder()
    named = os.environ.get(module.OUTDIR_ENV)
    return Path(named) if named else module.DEFAULT_OUTDIR


def _default_corpus() -> Path:
    module = builder()
    named = os.environ.get(module.CORPUS_ENV)
    return Path(named) if named else module.DEFAULT_CORPUS


def _pinned_digest() -> str:
    return vault().DIGEST_FILE.read_text(encoding="utf-8").strip()


def _write(out: Path, lines: Sequence[str]) -> None:
    """Die Zeilen der Form 2 nach out, mit Zeilenende LF; out liegt ausserhalb des Baums."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("".join(f"{line}\n" for line in lines))


def main(
    argv: Sequence[str],
    *,
    manifest: Path | None = None,
    draft_of: Callable[[Mapping[str, Any]], Any] | None = None,
    register: Path | None = None,
    archive_sha256: str | None = None,
) -> int:
    """Der Lauf. Die Schluesselwoerter sind Naehte fuer Tests: Manifest, Entwurf, Register."""
    try:
        held = arguments(argv)
    except SystemExit:
        return 2
    module = builder()
    try:
        if held.out is not None and not held.count_only:
            module.outside_repository(held.out.resolve().parent)
        if held.part == "holdout" and not held.reason.strip():
            raise Refused("der Holdout wird nur mit --reason geoeffnet")
        if held.part == "ci":
            folder = held.testset if held.testset is not None else CI_FOLDER
            source = ci_source(manifest or CI_MANIFEST, folder)
            make = draft_of or ci_draft
        else:
            testset = held.testset if held.testset is not None else _default_testset()
            if held.part == "holdout":
                # Vor dem ersten Lesen einer Holdout-Datei, auch vor dem Hashen: genau eine Zeile.
                vault().append_opening_record(
                    register,
                    reason=held.reason.strip(),
                    archive_sha256=archive_sha256 if archive_sha256 is not None else _pinned_digest(),
                )
            source = testset_source(held.part, testset, manifest or module.MANIFEST)
            make = draft_of or testset_drafts(_default_corpus())
        checked = _check_files(source)
        lines, aggregate = renew(source, make, lambda line: print(line, flush=True))
        after = _check_files(source)
    except module.Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"der Lauf brach ab ({type(error).__name__})\n")
        return 2
    aggregate["sha256_equal"] = min(checked, after)
    vault().assert_only_aggregates(aggregate)
    if held.out is not None and not held.count_only:
        _write(held.out, lines)
    documents = len(source.rows)
    print(
        f"REGOLD-TOTAL part={held.part} documents={documents} old_equal={aggregate['old_equal']}/{documents} "
        f"sha256_equal={aggregate['sha256_equal']}/{documents} lines_v2={aggregate['lines_v2']}",
        flush=True,
    )
    print(f"REGOLD-AGGREGATE {json.dumps(aggregate, sort_keys=True)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
