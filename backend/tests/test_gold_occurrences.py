"""Jedes Vorkommen eines Gold-Werts als eigene Stelle im Lesertext (Plan 04-24, G-1 und G-2).

04-ANNOTATION.md Abschnitt 5 hat gezeigt, dass das Konstruktionsgold Stellen
auslaesst, die geschwaerzt werden muessen: eine Kopfzeile, die auf Seite 2 stehen
bleibt, ist ein Leck, und ein Massstab, der diese Stelle nicht kennt, meldet sie
als sauber. Die Korrektur gehoert in den Erzeuger (ci/corpus/build_testset.py,
reader_marks), nicht in eine Auswertung, die Luecken wegrechnet.

Gehalten wird hier am oeffentlichen CI-Korpus im Baum und an kleinen Lesertexten,
die der Test aus einem Entwurf selbst zusammensetzt. Kein Test liest den
Entwicklungsteil oder den Holdout, damit alles in CI laeuft.

Die Hygieneregel bleibt (T-04-21): in einer Testmeldung stehen Kennungen, Stellen,
Kategorien und Fingerabdruecke, nie ein Wert. Auch die Werte des CI-Korpus sind
Kunstpersonen; die Regel gilt trotzdem, damit kein Test sie aufweicht.
"""

import functools
import importlib.util
import itertools
import json
from pathlib import Path
from types import ModuleType
from typing import Any, Final

from tests.conftest import REPO_ROOT

BUILDER: Final = REPO_ROOT / "ci" / "corpus" / "build_testset.py"
MERGE: Final = REPO_ROOT / "ci" / "annotate" / "merge.py"
MATCH: Final = REPO_ROOT / "ci" / "eval" / "match.py"
CI_MANIFEST: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus.json"
CI_FOLDER: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus"

#: Die Scan-Datei des Tracers: zwei Seiten, die Kopfzeile auf jeder (gemessen 25.12.2026).
SCAN_DOC: Final = "ci-de-pdf_scan-urteil"
#: Eine docx-Datei, deren Lesertext die Kopfzeile zweimal traegt (zwei Kopfteil-Varianten).
DOCX_DOC: Final = "ci-de-docx-ifg_antwort"


def load(name: str, path: Path) -> ModuleType:
    """Ein ci-Modul ueber seinen Pfad, geladen im Test (nie beim Einsammeln, Plan 02-12)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def builder() -> ModuleType:
    return load("gold_occurrences_build_testset", BUILDER)


@functools.cache
def fuse() -> ModuleType:
    return load("gold_occurrences_merge", MERGE)


@functools.cache
def matcher() -> ModuleType:
    return load("gold_occurrences_match", MATCH)


@functools.cache
def ci_rows() -> dict[str, dict[str, Any]]:
    held = json.loads(CI_MANIFEST.read_text(encoding="utf-8"))
    return {str(row["doc_id"]): row for row in held["files"]}


def fingerprint(value: str) -> str:
    return str(matcher().fingerprint(value))


@functools.cache
def ci_draft(doc_id: str) -> Any:
    """Der Entwurf einer CI-Datei, wie build_ci_corpus.py ihn baut: Teil ci, leere Sperrliste, salt 0."""
    row = ci_rows()[doc_id]
    module = builder()
    structure = module.self_written_structure(row["doctype"], row["language"])
    return module.draft(doc_id, row["doctype"], row["format"], "ci", structure, frozenset(), 0, row["language"])


@functools.cache
def ci_text(doc_id: str) -> str:
    """Der Lesertext einer CI-Datei, mit demselben Leser wie Positivkontrolle und merge.py."""
    row = ci_rows()[doc_id]
    return str(builder().extracted_text(CI_FOLDER / row["name"], row["format"]))


@functools.cache
def ci_located(doc_id: str) -> Any:
    return builder().reader_marks(ci_draft(doc_id), ci_text(doc_id))


def header_mark(made: Any) -> Any:
    """Die Gold-Einsetzung der Kopfzeile: die einzige Gold-Marke im Block header."""
    header = made.blocks[0]
    assert header.kind == "header"
    inside = [mark for mark in made.gold if mark.end <= len(header.text)]
    assert len(inside) == 1, len(inside)
    return inside[0]


def place_view(marks: Any) -> list[tuple[int, int, str, str, int]]:
    """Stellen ohne Wert: Anfang, Ende, Kategorie, Fingerabdruck, occurrence."""
    return [(mark.start, mark.end, mark.category, fingerprint(mark.text), mark.occurrence) for mark in marks]


# -- Test 1: die Kopfzeile je Seite ist eine eigene Gold-Stelle -------------------------------


def test_the_header_of_every_scan_page_is_its_own_gold_place() -> None:
    made = ci_draft(SCAN_DOC)
    pages = builder().pages_of(made.blocks)
    # Der Tracer braucht eine zweite Seite; sonst gibt es keine Folgestelle zu zeigen.
    assert len(pages) == 2
    header = header_mark(made)

    lines = [mark for mark in ci_located(SCAN_DOC).gold if mark.source_start == header.start]

    assert len(lines) == len(pages)
    assert [mark.occurrence for mark in lines] == list(range(len(pages)))
    assert {mark.category for mark in lines} == {"PERSON"}
    assert {mark.source_end for mark in lines} == {header.end}
    assert all(mark.placed for mark in lines)
    # Jede Seite ihre eigene Stelle: keine zwei Zeilen teilen ein Zeichen.
    spots = sorted((mark.start, mark.end) for mark in lines)
    assert all(first[1] <= second[0] for first, second in itertools.pairwise(spots))
    # Gegenkontrolle: der Lesertext traegt die Kopfzeile wirklich so oft, wie es Seiten gibt.
    text = ci_text(SCAN_DOC)
    assert text.count("\x0c") == len(pages)


def test_a_header_variant_of_an_office_file_is_its_own_gold_place() -> None:
    """docx: LibreOffice schreibt die Kopfzeile in zwei Kopfteile, der Leser liest beide."""
    made = ci_draft(DOCX_DOC)
    header = header_mark(made)

    lines = [mark for mark in ci_located(DOCX_DOC).gold if mark.source_start == header.start]

    assert [mark.occurrence for mark in lines] == [0, 1]
    assert all(mark.placed and mark.rule in ("insert", "F1") for mark in lines)
    assert [mark.rule for mark in lines] == ["insert", "F1"]


def test_every_insertion_of_a_ci_document_is_placed_once_with_occurrence_zero() -> None:
    for doc_id in sorted(ci_rows()):
        made = ci_draft(doc_id)
        located = ci_located(doc_id)
        firsts = [mark for mark in located.gold if mark.occurrence == 0]
        assert len(firsts) == len(made.gold), doc_id
        assert sorted(mark.source_start for mark in firsts) == sorted(mark.start for mark in made.gold), doc_id
        assert all(mark.rule == "insert" for mark in firsts), doc_id
        zones = located.zones
        assert len(zones) == len(made.zones), doc_id


# -- Test 2: jede Zeile der Form 2 steht woertlich und exakt auffindbar im Lesertext -------------


def test_every_placed_line_reads_exactly_where_it_stands() -> None:
    find = matcher().find_spans
    checked = 0
    for doc_id in sorted(ci_rows()):
        text = ci_text(doc_id)
        for mark in ci_located(doc_id).marks:
            if not mark.placed:
                continue
            assert mark.read == text[mark.start : mark.end], (doc_id, mark.start, mark.category)
            spots = [(found.start, found.end) for found in find(text, mark.read, max_deviations=0)]
            assert (mark.start, mark.end) in spots, (doc_id, mark.start, mark.category)
            checked += 1
    # Positivkontrolle: wirklich gezaehlt, nicht leer durchgelaufen (11 Dateien, je 18 plus 6).
    assert checked >= 11 * 20


def test_an_unplaced_line_keeps_the_generator_place_and_says_so() -> None:
    """Ein Wert, den keine Regel exakt verortet, bleibt mit Erzeugerkoordinaten im Gold."""
    module = builder()
    made = ci_draft(SCAN_DOC)
    header = header_mark(made)
    # Der Lesertext ohne den Wert der Kopfzeile: keine Stelle traegt ihn mehr.
    text = ci_text(SCAN_DOC).replace(header.text, "Qqqq")

    located = module.reader_marks(made, text)

    lost = [mark for mark in located.gold if mark.source_start == header.start]
    assert len(lost) == 1
    assert not lost[0].placed
    assert (lost[0].start, lost[0].end) == (header.start, header.end)
    assert lost[0].coords == "source"
    assert lost[0].read == ""


# -- Test 3: der Entwurf ist derselbe wie der der eingecheckten Dateien ------------------------


def test_the_old_form_of_every_ci_draft_equals_its_manifest_entry_field_by_field() -> None:
    module = builder()
    for doc_id, row in sorted(ci_rows().items()):
        made = ci_draft(doc_id)
        lines = [json.loads(line) for line in module._gold_lines(made)]
        gold = [
            {key: line[key] for key in ("start", "end", "text", "category", "origin")}
            for line in lines
            if line["type"] == "gold"
        ]
        keys = ("start", "end", "target", "trap")
        zones = [{key: line[key] for key in keys} for line in lines if line["type"] == "zone"]
        assert [fingerprint(json.dumps(entry, sort_keys=True)) for entry in gold] == [
            fingerprint(json.dumps(entry, sort_keys=True)) for entry in row["gold"]
        ], doc_id
        assert zones == row["traps"], doc_id


def test_the_form_two_lines_carry_reader_coordinates_and_the_context_fields() -> None:
    module = builder()
    made = ci_draft(SCAN_DOC)
    located = ci_located(SCAN_DOC)

    lines = [json.loads(line) for line in module._gold_lines_v2(made, located)]

    gold = [line for line in lines if line["type"] == "gold"]
    zones = [line for line in lines if line["type"] == "zone"]
    assert len(gold) == len(located.gold)
    assert len(zones) == len(located.zones)
    for line in gold:
        assert line["form"] == 2
        assert line["coords"] == ("reader" if line["placed"] else "source")
        assert line["doc_id"] == SCAN_DOC
        assert (line["doctype"], line["format"], line["language"], line["level"]) == ("urteil", "pdf_scan", "de", "E1")
        wanted = {"start", "end", "text", "read", "occurrence", "source_start", "source_end", "category", "origin"}
        assert wanted <= set(line)
    for line in zones:
        assert line["form"] == 2
        assert {"start", "end", "read", "occurrence", "source_start", "source_end", "target", "trap"} <= set(line)
    # Die alte Form bleibt die alte: _gold_lines traegt kein Feld der Form 2.
    assert all("form" not in json.loads(line) for line in module._gold_lines(made))


# -- Test 4: merge.py uebernimmt Zeilen in Lesertext-Koordinaten ohne Neuverortung --------------


def reader_entries(doc_id: str) -> list[dict[str, Any]]:
    module = builder()
    lines = [json.loads(line) for line in module._gold_lines_v2(ci_draft(doc_id), ci_located(doc_id))]
    return [line for line in lines if line["type"] == "gold"]


def test_merge_takes_reader_lines_as_they_stand_and_misses_none() -> None:
    module = fuse()
    entries = [entry for entry in reader_entries(SCAN_DOC) if entry["placed"]]
    exact = functools.partial(matcher().find_spans, max_deviations=0)

    placed, unlocatable = module.gold_in_text({SCAN_DOC: ci_text(SCAN_DOC)}, entries, exact)

    assert unlocatable == []
    assert sorted((entry["start"], entry["end"]) for entry in placed) == sorted(
        (entry["start"], entry["end"]) for entry in entries
    )
    # Mehr Stellen als Einsetzungen: die Kopfzeile auf Seite 2 ist dabei.
    insertions = sum(1 for entry in entries if entry["occurrence"] == 0)
    assert len(placed) > insertions


def test_merge_counts_a_reader_line_whose_read_does_not_stand_there_and_never_moves_it() -> None:
    """Gegenkontrolle: eine verschobene Zeile wird gezaehlt, nicht an eine andere Stelle gelegt."""
    module = fuse()
    entries = [entry for entry in reader_entries(SCAN_DOC) if entry["placed"]]
    broken = dict(entries[0])
    broken["start"] += 1
    broken["end"] += 1
    exact = functools.partial(matcher().find_spans, max_deviations=0)

    placed, unlocatable = module.gold_in_text({SCAN_DOC: ci_text(SCAN_DOC)}, [broken, *entries[1:]], exact)

    assert unlocatable == [(SCAN_DOC, broken["category"])]
    assert len(placed) == len(entries) - 1
    assert (broken["start"], broken["end"]) not in {(entry["start"], entry["end"]) for entry in placed}


def test_merge_counts_an_unplaced_line_of_form_two_and_never_places_it() -> None:
    module = fuse()
    entries = reader_entries(SCAN_DOC)
    lost = dict(entries[0])
    lost.update({"coords": "source", "placed": False, "read": ""})
    exact = functools.partial(matcher().find_spans, max_deviations=0)

    placed, unlocatable = module.gold_in_text({SCAN_DOC: ci_text(SCAN_DOC)}, [lost], exact)

    assert placed == []
    assert unlocatable == [(SCAN_DOC, lost["category"])]


def test_merge_keeps_the_old_way_for_lines_without_coords() -> None:
    """Die eingefrorenen Zahlen aus 04-20 bleiben reproduzierbar: alte Zeilen werden neu verortet."""
    module = fuse()
    text = "Vorgang 7/2026\nSehr geehrte Frau Anna Beispiel, Ihr Antrag.\n"
    gold = [{"doc_id": "d", "start": 0, "end": 13, "text": "Anna Beispiel", "category": "PERSON"}]
    exact = functools.partial(matcher().find_spans, max_deviations=0)

    placed, unlocatable = module.gold_in_text({"d": text}, gold, exact)

    start = text.index("Anna Beispiel")
    assert [(entry["start"], entry["end"]) for entry in placed] == [(start, start + 13)]
    assert unlocatable == []
