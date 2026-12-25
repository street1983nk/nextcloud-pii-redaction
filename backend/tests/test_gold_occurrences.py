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

import ast
import functools
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import REPO_ROOT
from tests.test_canary_hygiene import plaintext_hits

BUILDER: Final = REPO_ROOT / "ci" / "corpus" / "build_testset.py"
MERGE: Final = REPO_ROOT / "ci" / "annotate" / "merge.py"
MATCH: Final = REPO_ROOT / "ci" / "eval" / "match.py"
CI_MANIFEST: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus.json"
CI_FOLDER: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus"
REGOLD: Final = REPO_ROOT / "ci" / "corpus" / "regold.py"
HOLDOUT: Final = REPO_ROOT / "ci" / "eval" / "holdout.py"

#: Der Stand des Baums, den eine Oeffnung des Holdouts durch regold.py ins Register schreibt
#: (Hinweis 8 aus 04-SECURITY.md, Owner-Freigabe 25.12.2026, Plan 04-32).
HOLDOUT_COMMIT: Final = "4" * 40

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

GOLD_KEYS: Final = ("start", "end", "text", "category", "origin")


def old_form(entries: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    """Die alte Form aus dem Manifest: seit Plan 04-25 die Einsetzungen der Form 2 an ihrer Erzeugerstelle.

    Bewusst hier nachgerechnet und nicht ueber regold._ci_lines: die Gegenprobe nimmt nie das
    Muster der Umsetzung.
    """
    made: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get("form") == 2:
            if int(entry["occurrence"]):
                continue
            entry = {**entry, "start": entry["source_start"], "end": entry["source_end"]}
        made.append({key: entry[key] for key in keys})
    return made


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
            fingerprint(json.dumps(entry, sort_keys=True)) for entry in old_form(row["gold"], GOLD_KEYS)
        ], doc_id
        assert zones == old_form(row["traps"], keys), doc_id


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
        wanted = {
            "start",
            "end",
            "text",
            "read",
            "read_deviations",
            "occurrence",
            "source_start",
            "source_end",
            "category",
            "origin",
        }
        assert wanted <= set(line)
    for line in zones:
        assert line["form"] == 2
        assert {
            "start",
            "end",
            "read",
            "read_deviations",
            "occurrence",
            "source_start",
            "source_end",
            "target",
            "trap",
        } <= set(line)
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


# -- Task 2: kleine Entwuerfe, die der Test selbst zusammensetzt --------------------------------

#: Die vier deutschen CI-Dateien, eine je Format.
GERMAN_DOCS: Final = (
    "ci-de-pdf_text-bescheid",
    "ci-de-pdf_scan-urteil",
    "ci-de-docx-ifg_antwort",
    "ci-de-odt-buergerbrief",
)
#: Ein langer und ein kurzer Ort, beide erfunden.
LONG_CITY: Final = "Platzhalterbrück"
SHORT_CITY: Final = "Ulm"
#: Der lange Ort, wie eine Texterkennung ihn mit einem falschen Zeichen liest (eine Abweichung).
MISREAD_CITY: Final = "Platzha1terbrück"
#: Dieselbe Zahl Abweichungen an anderer Stelle des Werts: ein zweiter toleranter Kandidat.
OTHER_MISREAD: Final = "Platzhaltcrbrück"


def gold(text: str, category: str) -> Any:
    return builder().Insert(text=text, kind="gold", category=category, origin="de")


def trap(text: str) -> Any:
    return builder().Insert(text=text, kind="trap", target="traps", trap="authority_address")


def small_draft(*blocks: tuple[str, dict[str, Any]]) -> Any:
    """Ein Entwurf aus eigenen Vorlagen: je Block (Vorlage, Plaetze)."""
    module = builder()
    made = module.Draft(
        doc_id="test-small",
        doctype="bescheid",
        fmt="pdf_text",
        part="ci",
        structure=module.self_written_structure("bescheid", "de"),
        blocks=tuple(module.Block("paragraph", module.fill(template, slots)) for template, slots in blocks),
    )
    made.marks = module._marks(made)
    return made


def copies_of(located: Any) -> list[Any]:
    return [mark for mark in located.gold if mark.occurrence > 0]


# -- F1: Rahmen-Folgestellen in allen vier Formaten ---------------------------------------------


@pytest.mark.parametrize("doc_id", GERMAN_DOCS)
def test_f1_a_repeated_header_is_a_copy_in_every_format(doc_id: str) -> None:
    made = ci_draft(doc_id)
    header = header_mark(made)
    text = made.text + "\n" + made.blocks[0].text

    located = builder().reader_marks(made, text)

    lines = [mark for mark in copies_of(located) if mark.source_start == header.start]
    assert [(mark.rule, mark.occurrence) for mark in lines] == [("F1", 1)]
    # Gegenkontrolle: dieselbe Zeile mit anderem Rahmen ist keine Rahmen-Folgestelle.
    other = made.text + "\nAnlage " + header.text + " Ende"
    moved = builder().reader_marks(made, other)
    assert [mark.rule for mark in copies_of(moved) if mark.source_start == header.start] in ([], ["F2"])


def test_f1_a_house_number_is_never_repeated_even_in_its_frame() -> None:
    made = small_draft(("Hausnummer {house} im Hof", {"house": gold("12", "HOUSE_NUMBER")}))
    text = made.text + "\nHausnummer 12 im Hof"

    located = builder().reader_marks(made, text)

    assert copies_of(located) == []
    assert located.short_unmarked == ("HOUSE_NUMBER",)
    # Gegenkontrolle: derselbe Wert als andere Kategorie wird im Rahmen wiederholt.
    street = small_draft(("Hausnummer {house} im Hof", {"house": gold("12", "STREET")}))
    assert [mark.rule for mark in copies_of(builder().reader_marks(street, text))] == ["F1"]


# -- F2 und F3: lange Werte ueberall, kurze nur im Rahmen ----------------------------------------


def test_f2_a_long_value_counts_at_every_other_standalone_place() -> None:
    made = small_draft(("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}))
    text = made.text + f"\nDie Akte liegt in {LONG_CITY} vor."

    located = builder().reader_marks(made, text)

    assert [(mark.rule, mark.category) for mark in copies_of(located)] == [("F2", "CITY")]
    assert located.short_unmarked == ()
    # Gegenkontrolle: ein Wert, der nur in einem Wort steckt, steht nicht fuer sich.
    glued = builder().reader_marks(made, made.text + f"\nDie {LONG_CITY}er Akte.")
    assert copies_of(glued) == []


def test_f3_a_short_value_without_frame_is_only_counted() -> None:
    made = small_draft(("Wohnort {city}.", {"city": gold(SHORT_CITY, "CITY")}))
    text = made.text + f"\nDie Akte liegt in {SHORT_CITY} vor."

    located = builder().reader_marks(made, text)

    assert copies_of(located) == []
    assert located.short_unmarked == ("CITY",)
    # Gegenkontrolle: im selben Rahmen ist auch der kurze Wert eine Folgestelle.
    framed = builder().reader_marks(made, made.text + f"\nWohnort {SHORT_CITY}.")
    assert [mark.rule for mark in copies_of(framed)] == ["F1"]
    assert framed.short_unmarked == ()


# -- A: nie in oder an einer Falle, nie in einer vergebenen Gold-Stelle --------------------------


def trap_draft() -> Any:
    return small_draft(
        ("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}),
        ("{authority}", {"authority": trap(f"Stadt {LONG_CITY}, Rathausplatz 1")}),
    )


def test_a_no_copy_lies_inside_a_trap_with_the_same_city() -> None:
    made = trap_draft()

    located = builder().reader_marks(made, made.text)

    assert all(mark.placed for mark in located.marks)
    assert copies_of(located) == []
    # Gegenkontrolle: dieselbe Stadt ausserhalb der Falle ist eine Folgestelle.
    outside = builder().reader_marks(made, made.text + f"\nGruss aus {LONG_CITY}.")
    assert [mark.rule for mark in copies_of(outside)] == ["F2"]


def test_a_no_copy_stands_right_at_a_trap() -> None:
    made = trap_draft()
    authority = made.zones[0].text
    text = made.text.replace(authority, f"{authority} {LONG_CITY}")

    located = builder().reader_marks(made, text)

    assert copies_of(located) == []


def test_a_no_copy_lies_inside_another_gold_place_of_the_ci_corpus() -> None:
    """N: der Nachname in einem vollen Namen ist keine eigene Spanne, an keiner Datei."""
    for doc_id in sorted(ci_rows()):
        located = ci_located(doc_id)
        places = [(mark.start, mark.end) for mark in located.gold if mark.placed]
        zones = [(mark.start, mark.end) for mark in located.zones if mark.placed]
        for mark in copies_of(located):
            others = [spot for spot in places if spot != (mark.start, mark.end)]
            assert not any(spot[0] < mark.end and mark.start < spot[1] for spot in others + zones), doc_id


def test_a_the_trap_kinds_stay_as_the_owner_decided() -> None:
    synth = load("gold_occurrences_synth", REPO_ROOT / "ci" / "corpus" / "synth.py")
    assert synth.TRAP_KINDS == (
        "official",
        "deadline_date",
        "postcode_without_address",
        "iban_bad_checksum",
        "court_file_number",
        "authority_address",
    )


# -- N: Nachname allein und Initiale jeder Person des Dokuments ------------------------------------


def person_with_long_family() -> tuple[str, Any]:
    """Eine CI-Datei, deren zweite Person einen Nachnamen ab 8 Zeichen traegt."""
    module = matcher()
    for doc_id in sorted(ci_rows()):
        made = ci_draft(doc_id)
        second = made.persons[1]
        if len(module.normalise(second.family).text) >= builder().LONG_VALUE:
            return doc_id, second
    raise AssertionError("keine CI-Datei traegt einen langen zweiten Nachnamen")


def test_n_the_family_name_alone_of_the_second_person_is_gold() -> None:
    doc_id, second = person_with_long_family()
    made = ci_draft(doc_id)
    full = next(mark for mark in made.gold if mark.text == second.full)
    text = made.text + f"\nVermerk zu {second.family} liegt vor."

    located = builder().reader_marks(made, text)

    lines = [mark for mark in copies_of(located) if mark.rule == "N"]
    assert len(lines) == 1
    assert (lines[0].category, lines[0].source_start) == ("PERSON", full.start)
    assert fingerprint(lines[0].text) == fingerprint(second.family)
    # Gegenkontrolle: ohne die zusaetzliche Stelle gibt es keine Zeile der Regel N.
    assert [mark for mark in copies_of(ci_located(doc_id)) if mark.rule == "N"] == []


def test_n_an_initial_alone_is_short_and_only_counted() -> None:
    made = ci_draft("ci-de-pdf_text-bescheid")
    first = made.persons[0]
    base = builder().reader_marks(made, made.text)
    text = made.text + f"\nVermerk zu {first.initial} liegt vor."

    located = builder().reader_marks(made, text)

    assert len(copies_of(located)) == len(copies_of(base))
    assert len(located.short_unmarked) == len(base.short_unmarked) + 1
    assert located.short_unmarked.count("PERSON") == base.short_unmarked.count("PERSON") + 1


def test_n_the_three_persons_of_a_draft_are_the_ones_in_its_gold() -> None:
    for doc_id in sorted(ci_rows()):
        made = ci_draft(doc_id)
        fulls = {fingerprint(mark.text) for mark in made.gold if mark.category == "PERSON"}
        assert len(made.persons) == 3, doc_id
        assert all(fingerprint(person.full) in fulls for person in made.persons), doc_id


# -- U: ein Wert ueber einem Zeilenumbruch wird mit seiner Umbruchform verortet ---------------------


def iban_of(made: Any) -> Any:
    return next(mark for mark in made.gold if mark.category == "IBAN")


def test_u_a_value_broken_with_a_hyphen_is_placed_exactly() -> None:
    made = ci_draft("ci-de-pdf_text-bescheid")
    value = iban_of(made).text
    broken = value[:10] + "-\n" + value[10:]
    text = made.text.replace(value, broken, 1)

    located = builder().reader_marks(made, text)

    mark = next(mark for mark in located.gold if mark.source_start == iban_of(made).start and mark.occurrence == 0)
    assert mark.placed
    assert mark.wrapped
    assert "\n" in mark.read
    assert mark.read == text[mark.start : mark.end]
    spots = [(found.start, found.end) for found in matcher().find_spans(text, mark.read, max_deviations=0)]
    assert (mark.start, mark.end) in spots


def test_u_a_space_at_the_same_place_is_no_line_break() -> None:
    made = ci_draft("ci-de-pdf_text-bescheid")
    value = iban_of(made).text
    text = made.text.replace(value, value[:10] + " " + value[10:], 1)

    located = builder().reader_marks(made, text)

    mark = next(mark for mark in located.gold if mark.source_start == iban_of(made).start)
    # Regel U nimmt die Stelle nicht: ein schlichtes Leerzeichen ist kein Umbruch. Seit D-04-06
    # (Plan 04-25) ist sie aber eine Leseform an der erwarteten Stelle, mit einer Abweichung.
    assert not mark.wrapped
    assert (mark.placed, mark.read_deviations) == (True, 1)
    assert mark.read == text[mark.start : mark.end]


def test_u_a_name_broken_after_a_trailing_space_with_indentation_is_placed() -> None:
    made = ci_draft("ci-de-pdf_text-bescheid")
    first = made.persons[0]
    given, family = first.full.split(" ", 1)
    text = made.text.replace(first.full, f"{given} \n   {family}", 1)

    located = builder().reader_marks(made, text)

    full = next(mark for mark in made.gold if mark.text == first.full)
    mark = next(mark for mark in located.gold if mark.source_start == full.start and mark.occurrence == 0)
    assert mark.placed
    assert mark.wrapped


def test_u_every_insertion_of_the_scan_tracer_is_placed() -> None:
    """Gemessen am 25.12.2026: ohne Regel U blieb ein Name, den der Scan ueber zwei Zeilen legt, offen."""
    located = ci_located(SCAN_DOC)

    assert [mark.category for mark in located.gold if not mark.placed] == []
    assert any(mark.wrapped for mark in located.gold)


# -- unverortete Eintraege: gezaehlt nach Ursache, nie erfunden ------------------------------------


def test_an_unplaced_value_names_its_cause() -> None:
    """zeichen: nur tolerant lesbar, aber nicht an der erwarteten Stelle; fehlt: gar nicht."""
    made = small_draft(("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}))
    elsewhere = made.text.replace(LONG_CITY, "Qqqq") + f"\nAnderswo liegt {OTHER_MISREAD} vor."

    glyph = builder().reader_marks(made, elsewhere)
    gone = builder().reader_marks(made, made.text.replace(LONG_CITY, "Qqqq"))

    assert [(mark.placed, mark.cause) for mark in glyph.gold] == [(False, "zeichen")]
    assert [(mark.placed, mark.cause) for mark in gone.gold] == [(False, "fehlt")]


# -- D-04-06 Weg a: die Leseform eines Werts, den die Texterkennung anders liest (Plan 04-25) -----
#
# Owner 25.12.2026: text bleibt der eingesetzte Originalwert, read ist die exakte Lesart an der
# vom Rahmen erwarteten Stelle, beim Bau tolerant gefunden und mit der Zahl der Abweichungen
# vermerkt. Der spaetere Abgleich bleibt exakt (max_deviations=0).


def reading_view(mark: Any) -> tuple[bool, str, str, str, int]:
    """Eine Zeile ohne Wert: verortet, coords, Fingerabdruck von Wert und Lesart, Abweichungen."""
    return (mark.placed, mark.coords, fingerprint(mark.text), fingerprint(mark.read), mark.read_deviations)


def test_d0406_a_misread_insertion_carries_its_exact_reading_and_its_deviations() -> None:
    made = small_draft(("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}))
    text = made.text.replace(LONG_CITY, MISREAD_CITY)

    located = builder().reader_marks(made, text)

    [mark] = located.gold
    assert reading_view(mark) == (True, "reader", fingerprint(LONG_CITY), fingerprint(MISREAD_CITY), 1)
    assert (mark.rule, mark.occurrence, mark.wrapped) == ("insert", 0, False)
    assert mark.read == text[mark.start : mark.end]
    # Der gespeicherte Befund ist exakt: der spaetere Abgleich ohne Toleranz findet ihn genau dort.
    spots = [(found.start, found.end) for found in matcher().find_spans(text, mark.read, max_deviations=0)]
    assert (mark.start, mark.end) in spots


def test_d0406_of_two_tolerant_candidates_only_the_expected_place_is_taken() -> None:
    made = small_draft(("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}))
    text = made.text.replace(LONG_CITY, MISREAD_CITY) + f"\nAnderswo liegt {OTHER_MISREAD} vor."

    located = builder().reader_marks(made, text)

    [mark] = located.gold
    assert (mark.start, mark.end) == (text.index(MISREAD_CITY), text.index(MISREAD_CITY) + len(MISREAD_CITY))
    assert fingerprint(mark.read) == fingerprint(MISREAD_CITY)
    # Gegenkontrolle: steht an der erwarteten Stelle nichts mehr, wird der andere Kandidat
    # trotzdem nicht genommen; sein Rahmen ist ein anderer.
    alone = builder().reader_marks(
        made, made.text.replace(LONG_CITY, "Qqqq") + f"\nAnderswo liegt {OTHER_MISREAD} vor."
    )
    assert [(mark.placed, mark.read, mark.read_deviations) for mark in alone.gold] == [(False, "", 0)]


def test_d0406_without_a_frame_only_the_place_the_neighbours_expect_counts() -> None:
    made = small_draft(("{city}", {"city": gold(LONG_CITY, "CITY")}))
    near = made.text.replace(LONG_CITY, MISREAD_CITY)

    placed = builder().reader_marks(made, near)
    far = builder().reader_marks(made, "Vorspann " * 12 + near)

    assert [reading_view(mark)[0] for mark in placed.gold] == [True]
    assert [(mark.placed, mark.cause) for mark in far.gold] == [(False, "zeichen")]


def test_d0406_two_candidates_equally_near_leave_the_value_open() -> None:
    """Ein Gleichstand ist keine Stelle: lieber eine offene Zaehlung als eine geratene."""
    made = small_draft(("Bitte beachten Sie die Frist", {}), ("{city}", {"city": gold(LONG_CITY, "CITY")}))
    expected = made.gold[0].start
    prefix = "Bitte beachten Sie "
    tie = prefix + MISREAD_CITY + " un " + OTHER_MISREAD
    # Beide Kandidaten liegen gleich weit neben der Erwartung der Nachbarn (ohne Rahmen).
    assert expected - tie.index(MISREAD_CITY) == tie.index(OTHER_MISREAD) - expected

    open_ = builder().reader_marks(made, tie)
    nearer = builder().reader_marks(made, prefix + MISREAD_CITY + " und " + OTHER_MISREAD)

    assert [mark.placed for mark in open_.gold] == [False]
    assert [(mark.placed, mark.start) for mark in nearer.gold] == [(True, len(prefix))]


def test_d0406_a_reading_the_exact_search_does_not_find_there_is_never_stored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regel 4 von _tolerant_spots: der gespeicherte Befund muss exakt wiederfindbar sein."""
    module = builder()
    made = small_draft(("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}))
    text = made.text.replace(LONG_CITY, MISREAD_CITY)
    real = module.match().find_spans

    def blind(haystack: str, value: str, *, max_deviations: int | None = None) -> Any:
        if max_deviations == 0 and value == MISREAD_CITY:
            return ()
        return real(haystack, value, max_deviations=max_deviations)

    monkeypatch.setattr(module.match(), "find_spans", blind)

    located = module.reader_marks(made, text)

    assert [(mark.placed, mark.read) for mark in located.gold] == [(False, "")]


def test_d0406_a_misread_trap_is_placed_with_its_reading() -> None:
    """Die 42 Fallen am Entwicklungsteil ohne exakte Stelle (04-24) laufen denselben Weg."""
    made = trap_draft()
    authority = made.zones[0].text
    misread = authority.replace("Rathausplatz", "Rathausp1atz")
    text = made.text.replace(authority, misread)

    located = builder().reader_marks(made, text)

    [zone] = located.zones
    assert (zone.placed, fingerprint(zone.read), zone.read_deviations) == (True, fingerprint(misread), 1)
    assert zone.read == text[zone.start : zone.end]
    # Ausschluss A gilt weiter: der Ort in der verorteten Falle ist keine Folgestelle.
    assert copies_of(located) == []


def test_d0406_an_exact_place_carries_no_deviation_at_any_ci_document() -> None:
    lines = 0
    for doc_id in sorted(ci_rows()):
        for mark in ci_located(doc_id).marks:
            assert mark.read_deviations == 0, (doc_id, mark.start, mark.category)
            lines += 1
    assert lines >= 11 * 20


def test_d0406_the_form_two_line_names_its_deviations() -> None:
    made = small_draft(("Wohnort {city}.", {"city": gold(LONG_CITY, "CITY")}))
    located = builder().reader_marks(made, made.text.replace(LONG_CITY, MISREAD_CITY))

    [line] = [json.loads(line) for line in builder()._gold_lines_v2(made, located)]

    assert (line["read_deviations"], line["coords"], line["placed"]) == (1, "reader", True)
    assert fingerprint(line["read"]) == fingerprint(MISREAD_CITY)
    assert fingerprint(line["text"]) == fingerprint(LONG_CITY)


# -- der Bau schreibt Form 2 -------------------------------------------------------------------------


def test_the_build_writes_lines_of_form_two_and_counts_them(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = builder()
    made = ci_draft(SCAN_DOC)
    row = ci_rows()[SCAN_DOC]
    data = (CI_FOLDER / row["name"]).read_bytes()
    monkeypatch.setattr(module, "draft", lambda *_args, **_kwargs: made)
    monkeypatch.setattr(module, "write_document", lambda *_args, **_kwargs: ("ok", data))
    job = module.Job("development", "pdf_scan", "urteil", 1, "de")
    structure = module.self_written_structure("urteil", "de")
    lines: list[str] = []

    built = module._one(job, structure, frozenset(), tmp_path, tmp_path, lines, tmp_path)

    assert built is not None
    held = [json.loads(line) for line in lines]
    assert all(line["form"] == 2 for line in held)
    spans = [line for line in held if line["type"] == "gold"]
    assert built.gold_spans == len(spans) == len(ci_located(SCAN_DOC).gold)
    assert built.gold_spans > len(made.gold)
    assert sum(built.gold_counts.values()) == built.gold_spans


# -- der Gold-Nachzug ohne Neubau (ci/corpus/regold.py) -------------------------------------------------


@functools.cache
def regold() -> ModuleType:
    return load("gold_occurrences_regold", REGOLD)


@functools.cache
def vault() -> ModuleType:
    """Der Tresor: er allein kennt die Namen des Klartext-Ordners und seiner Golddateien (Plan 04-31)."""
    return load("gold_occurrences_vault", HOLDOUT)


def plain_gold_path() -> str:
    """Wie local_manifest.json die Golddatei des Holdouts nennt: relativ, in POSIX-Form."""
    return f"{vault().PLAIN_DIRNAME}/{vault().PLAIN_GOLD}"


def ci_values() -> list[str]:
    return [str(entry["text"]) for row in ci_rows().values() for entry in row["gold"]]


def tree_digests() -> dict[str, str]:
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(CI_FOLDER.iterdir())}


def test_regold_over_the_ci_corpus_holds_the_old_form_and_moves_no_file(capsys: pytest.CaptureFixture[str]) -> None:
    before = tree_digests()
    manifest = CI_MANIFEST.read_bytes()

    code = regold().main(["--part", "ci", "--count-only"])

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    docs = [line for line in said.out.splitlines() if line.startswith("REGOLD-DOC ")]
    assert len(docs) == len(ci_rows())
    assert all(line.endswith("result=ok") and " v1=18 " in line for line in docs)
    total = next(line for line in said.out.splitlines() if line.startswith("REGOLD-TOTAL "))
    assert f"old_equal={len(ci_rows())}/{len(ci_rows())}" in total
    assert f"sha256_equal={len(ci_rows())}/{len(ci_rows())}" in total
    assert tree_digests() == before
    assert CI_MANIFEST.read_bytes() == manifest
    # Nur Kennungen und Zahlen: kein Gold-Wert im Protokoll (T-04-65). Gesucht wird nach den
    # Werten ab sechs Zeichen; eine Hausnummer "33" stuende sonst in jeder Zaehlung.
    values = [value for value in ci_values() if len(value) >= 6]
    hits = plaintext_hits(said.out + said.err, values)
    assert hits == 0
    # Positivkontrolle der Suche: sie sieht einen Wert, wo er steht.
    control = plaintext_hits("x " + values[0] + " y", values)
    assert control >= 1


def test_regold_stops_at_an_old_form_that_differs_and_names_only_a_fingerprint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    held = json.loads(CI_MANIFEST.read_text(encoding="utf-8"))
    changed = held["files"][0]
    secret = changed["gold"][0]["text"]
    changed["gold"][0]["text"] = secret + "x"
    manifest = tmp_path / "ci_corpus.json"
    manifest.write_text(json.dumps(held, ensure_ascii=False), encoding="utf-8", newline="\n")

    code = regold().main(["--part", "ci", "--count-only"], manifest=manifest)

    said = capsys.readouterr()
    assert code == 2
    assert changed["doc_id"] in said.err
    assert "fingerprint=" in said.err
    hits = plaintext_hits(said.out + said.err, [secret, secret + "x"])
    assert hits == 0


def test_regold_stops_at_a_file_from_another_build(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "ci_corpus"
    folder.mkdir()
    for path in CI_FOLDER.iterdir():
        (folder / path.name).write_bytes(path.read_bytes())
    victim = sorted(folder.iterdir())[0]
    victim.write_bytes(victim.read_bytes() + b"\n")

    code = regold().main(["--part", "ci", "--count-only", "--testset", str(folder)])

    said = capsys.readouterr()
    assert code == 2
    assert victim.stem in said.err
    assert "sha256" in said.err


def test_regold_refuses_an_output_inside_the_tree(capsys: pytest.CaptureFixture[str]) -> None:
    code = regold().main(["--part", "ci", "--out", str(REPO_ROOT / "ci" / "corpus" / "gold-v2.jsonl")])

    assert code == 2
    assert "Baum" in capsys.readouterr().err
    assert not (REPO_ROOT / "ci" / "corpus" / "gold-v2.jsonl").exists()


def test_regold_writes_form_two_only_outside_the_tree(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "gold-v2.jsonl"

    code = regold().main(["--part", "ci", "--out", str(out)])

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    raw = out.read_bytes()
    assert b"\r\n" not in raw
    lines = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    assert {line["form"] for line in lines} == {2}
    wanted = sum(len(ci_located(doc_id).marks) for doc_id in ci_rows())
    assert len(lines) == wanted


#: Was --write-manifest je Datei neu schreibt (Plan 04-25); jedes andere Feld bleibt, wie es ist.
RENEWED: Final = ("gold", "traps", "gold_spans", "gold_counts", "origin_counts")


def test_regold_writes_the_ci_manifest_of_form_two_and_keeps_every_other_field(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = tmp_path / "ci_corpus.json"
    manifest.write_bytes(CI_MANIFEST.read_bytes())
    before = tree_digests()

    code = regold().main(["--part", "ci", "--write-manifest"], manifest=manifest)

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    assert tree_digests() == before
    raw = manifest.read_bytes()
    assert raw.endswith(b"\n")
    assert b"\r\n" not in raw
    old = json.loads(CI_MANIFEST.read_text(encoding="utf-8"))
    new = json.loads(raw.decode("utf-8"))
    assert {key: value for key, value in old.items() if key not in ("files", "gold_spans")} == {
        key: value for key, value in new.items() if key not in ("files", "gold_spans")
    }
    assert new["gold_spans"] == sum(row["gold_spans"] for row in new["files"]) >= 198
    assert [row["doc_id"] for row in new["files"]] == [row["doc_id"] for row in old["files"]]
    for was, now in zip(old["files"], new["files"], strict=True):
        assert {key: value for key, value in was.items() if key not in RENEWED} == {
            key: value for key, value in now.items() if key not in RENEWED
        }, now["doc_id"]
        assert {entry["form"] for entry in [*now["gold"], *now["traps"]]} == {2}
        assert now["gold_spans"] == len(now["gold"]) == sum(now["gold_counts"].values())
        assert len(now["traps"]) == len(was["traps"])
        assert not any(key in entry for entry in now["gold"] for key in builder().DOCUMENT_FIELDS)
    # Der Abgleich der alten Form haelt auch ueber das geschriebene Manifest: ein zweiter Lauf.
    assert regold().main(["--part", "ci", "--count-only"], manifest=manifest) == 0
    assert manifest.read_bytes() == raw


@pytest.mark.parametrize("argv", [["--part", "development"], ["--part", "ci", "--count-only"]])
def test_regold_writes_the_manifest_only_for_the_ci_part_and_never_while_counting(
    argv: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = tmp_path / "ci_corpus.json"
    manifest.write_bytes(CI_MANIFEST.read_bytes())

    code = regold().main([*argv, "--write-manifest", "--testset", str(tmp_path)], manifest=manifest)

    assert code == 2
    assert "--write-manifest" in capsys.readouterr().err
    assert manifest.read_bytes() == CI_MANIFEST.read_bytes()


def prepared_testset(tmp_path: Path, part: str) -> tuple[Path, Path]:
    """Ein vorbereiteter Testsatz aus drei CI-Dateien, als waeren sie der Teil part."""
    module = builder()
    testset = tmp_path / "testset"
    folder = testset / (vault().PLAIN_DIRNAME if part == "holdout" else "documents")
    folder.mkdir(parents=True)
    rows = []
    lines: list[str] = []
    for doc_id in GERMAN_DOCS[:3]:
        row = dict(ci_rows()[doc_id])
        (folder / row["name"]).write_bytes((CI_FOLDER / row["name"]).read_bytes())
        rows.append(
            {
                "name": row["name"],
                "doc_id": doc_id,
                "sha256": row["sha256"],
                "bytes": row["bytes"],
                "part": part,
                "language": row["language"],
                "format": row["format"],
                "doctype": row["doctype"],
                "source_id": row["origin"]["source_id"],
                "attempts": 1,
            }
        )
        lines += module._gold_lines(ci_draft(doc_id))
    gold = folder / vault().PLAIN_GOLD if part == "holdout" else testset / "gold.jsonl"
    gold.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")
    manifest = tmp_path / "testset_manifest.json"
    manifest.write_text(json.dumps({"files": rows}, ensure_ascii=False), encoding="utf-8", newline="\n")
    return testset, manifest


def by_ci_draft(row: dict[str, Any]) -> Any:
    return ci_draft(str(row["doc_id"]))


def test_regold_over_a_prepared_development_part_holds_byte_for_byte(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    testset, manifest = prepared_testset(tmp_path, "development")
    register = tmp_path / "openings.jsonl"

    code = regold().main(
        ["--part", "development", "--testset", str(testset), "--count-only"],
        manifest=manifest,
        draft_of=by_ci_draft,
        register=register,
    )

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    assert "old_equal=3/3" in said.out
    assert not register.exists()


def counted_manifests(tmp_path: Path, testset: Path, manifest: Path) -> tuple[Path, dict[str, Any]]:
    """Beide Manifeste eines vorbereiteten Entwicklungsteils mit alten Zaehlungen und einer Holdout-Zeile."""
    module = builder()
    held = json.loads(manifest.read_text(encoding="utf-8"))
    for row in held["files"]:
        made = ci_draft(str(row["doc_id"]))
        row["gold_spans"] = len(made.gold)
        row["gold_counts"] = module._counts(mark.category for mark in made.gold)
        row["origin_counts"] = module._counts(mark.origin for mark in made.gold)
    holdout = {**held["files"][0], "doc_id": "de-hol-x", "name": "de-hol-x.pdf", "part": "holdout"}
    held["files"].append(holdout)
    held["gold_spans"] = sum(row["gold_spans"] for row in held["files"])
    manifest.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    gold = testset / "gold.jsonl"
    local = {
        "gold_spans": held["gold_spans"],
        "gold_file": {"path": "gold.jsonl", "sha256": hashlib.sha256(gold.read_bytes()).hexdigest(), "bytes": 1},
        "holdout_gold_file": {"path": plain_gold_path(), "sha256": "0" * 64, "bytes": 2},
        "files": [
            {key: row[key] for key in ("doc_id", "part", "gold_spans", "gold_counts", "origin_counts")}
            for row in held["files"]
        ],
    }
    target = tmp_path / "local_manifest.json"
    target.write_text(json.dumps(local, indent=1) + "\n", encoding="utf-8", newline="\n")
    return target, held


def test_regold_renews_the_gold_of_a_development_part_and_only_its_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    testset, manifest = prepared_testset(tmp_path, "development")
    local, before = counted_manifests(tmp_path, testset, manifest)
    gold = testset / "gold.jsonl"
    old = gold.read_bytes()
    (testset / "gold.v1.jsonl").write_bytes(old)
    argv = ["--part", "development", "--testset", str(testset), "--out", str(gold), "--write-manifest"]

    code = regold().main(argv, manifest=manifest, draft_of=by_ci_draft, local=local)

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    assert (testset / "gold.v1.jsonl").read_bytes() == old
    lines = [json.loads(line) for line in gold.read_text(encoding="utf-8").splitlines()]
    assert {line["form"] for line in lines} == {2}
    after = json.loads(manifest.read_text(encoding="utf-8"))
    spans = {
        doc_id: sum(1 for line in lines if line["type"] == "gold" and line["doc_id"] == doc_id)
        for doc_id in GERMAN_DOCS[:3]
    }
    for was, now in zip(before["files"], after["files"], strict=True):
        if was["part"] == "holdout":
            assert now == was
            continue
        assert {k: v for k, v in was.items() if k not in RENEWED} == {k: v for k, v in now.items() if k not in RENEWED}
        assert now["gold_spans"] == spans[now["doc_id"]] == sum(now["gold_counts"].values())
    assert after["gold_spans"] == sum(row["gold_spans"] for row in after["files"])
    beside = json.loads(local.read_text(encoding="utf-8"))
    assert beside["gold_file"]["sha256"] == hashlib.sha256(gold.read_bytes()).hexdigest()
    assert beside["gold_file"]["bytes"] == len(gold.read_bytes())
    assert beside["holdout_gold_file"] == {"path": plain_gold_path(), "sha256": "0" * 64, "bytes": 2}
    assert [row["gold_spans"] for row in beside["files"]] == [row["gold_spans"] for row in after["files"]]
    # Ein zweiter Lauf haelt die alte Form gegen gold.v1.jsonl, nicht gegen die neue gold.jsonl.
    again = ["--part", "development", "--testset", str(testset), "--count-only"]
    assert regold().main(again, manifest=manifest, draft_of=by_ci_draft) == 0


@pytest.mark.parametrize("case", ["ohne_v1", "out_daneben"])
def test_regold_renews_a_development_part_only_beside_its_archived_old_gold(
    case: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    testset, manifest = prepared_testset(tmp_path, "development")
    local, _ = counted_manifests(tmp_path, testset, manifest)
    held = manifest.read_bytes()
    if case == "out_daneben":
        (testset / "gold.v1.jsonl").write_bytes((testset / "gold.jsonl").read_bytes())
    out = testset / ("gold.jsonl" if case == "ohne_v1" else "anderswo.jsonl")
    argv = ["--part", "development", "--testset", str(testset), "--out", str(out), "--write-manifest"]

    code = regold().main(argv, manifest=manifest, draft_of=by_ci_draft, local=local)

    assert code == 2
    assert "--write-manifest" in capsys.readouterr().err
    assert manifest.read_bytes() == held
    assert not (testset / "anderswo.jsonl").exists()


def counted_holdout_manifests(tmp_path: Path, testset: Path, manifest: Path) -> tuple[Path, dict[str, Any]]:
    """Beide Manifeste eines vorbereiteten Holdouts mit alten Zaehlungen und einer Zeile des Entwicklungsteils."""
    module = builder()
    held = json.loads(manifest.read_text(encoding="utf-8"))
    for row in held["files"]:
        made = ci_draft(str(row["doc_id"]))
        row["gold_spans"] = len(made.gold)
        row["gold_counts"] = module._counts(mark.category for mark in made.gold)
        row["origin_counts"] = module._counts(mark.origin for mark in made.gold)
    development = {**held["files"][0], "doc_id": "de-dev-x", "name": "de-dev-x.pdf", "part": "development"}
    held["files"].append(development)
    held["gold_spans"] = sum(row["gold_spans"] for row in held["files"])
    manifest.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    gold = testset / vault().PLAIN_DIRNAME / vault().PLAIN_GOLD
    local = {
        "gold_spans": held["gold_spans"],
        "gold_file": {"path": "gold.jsonl", "sha256": "0" * 64, "bytes": 2},
        "holdout_gold_file": {
            "path": plain_gold_path(),
            "sha256": hashlib.sha256(gold.read_bytes()).hexdigest(),
            "bytes": 1,
        },
        "files": [
            {key: row[key] for key in ("doc_id", "part", "gold_spans", "gold_counts", "origin_counts")}
            for row in held["files"]
        ],
    }
    target = tmp_path / "local_manifest.json"
    target.write_text(json.dumps(local, indent=1) + "\n", encoding="utf-8", newline="\n")
    return target, held


def test_regold_renews_the_gold_of_a_holdout_beside_its_archived_old_gold_and_only_its_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Plan 04-26: der Holdout zieht nach dem Muster des Entwicklungsteils nach, mit genau einer Registerzeile."""
    testset, manifest = prepared_testset(tmp_path, "holdout")
    local, before = counted_holdout_manifests(tmp_path, testset, manifest)
    gold = testset / vault().PLAIN_DIRNAME / vault().PLAIN_GOLD
    old = gold.read_bytes()
    (testset / vault().PLAIN_DIRNAME / vault().PLAIN_GOLD_V1).write_bytes(old)
    register = tmp_path / "openings.jsonl"
    argv = [
        "--part",
        "holdout",
        "--testset",
        str(testset),
        "--out",
        str(gold),
        "--write-manifest",
        "--commit",
        HOLDOUT_COMMIT,
    ]

    code = regold().main(
        [*argv, "--reason", "Test Plan 04-26"],
        manifest=manifest,
        draft_of=by_ci_draft,
        register=register,
        archive_sha256="0" * 64,
        local=local,
    )

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    assert len(register.read_text(encoding="utf-8").splitlines()) == 1
    assert (testset / vault().PLAIN_DIRNAME / vault().PLAIN_GOLD_V1).read_bytes() == old
    raw = gold.read_bytes()
    assert b"\r\n" not in raw
    lines = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    assert {line["form"] for line in lines} == {2}
    after = json.loads(manifest.read_text(encoding="utf-8"))
    spans = {
        doc_id: sum(1 for line in lines if line["type"] == "gold" and line["doc_id"] == doc_id)
        for doc_id in GERMAN_DOCS[:3]
    }
    for was, now in zip(before["files"], after["files"], strict=True):
        if was["part"] == "development":
            assert now == was
            continue
        assert {k: v for k, v in was.items() if k not in RENEWED} == {k: v for k, v in now.items() if k not in RENEWED}
        assert now["gold_spans"] == spans[now["doc_id"]] == sum(now["gold_counts"].values())
    assert after["gold_spans"] == sum(row["gold_spans"] for row in after["files"])
    beside = json.loads(local.read_text(encoding="utf-8"))
    assert beside["holdout_gold_file"]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert beside["holdout_gold_file"]["bytes"] == len(raw)
    assert beside["holdout_gold_file"]["path"] == plain_gold_path()
    # Der Entwicklungsteil wurde nicht gelesen, auch nicht zum Hashen: sein Eintrag bleibt.
    assert beside["gold_file"] == {"path": "gold.jsonl", "sha256": "0" * 64, "bytes": 2}
    assert [row["gold_spans"] for row in beside["files"]] == [row["gold_spans"] for row in after["files"]]
    # Ein zweiter Lauf haelt die alte Form gegen die alte Golddatei des Holdouts, nicht gegen die neue.
    again = [
        "--part",
        "holdout",
        "--testset",
        str(testset),
        "--count-only",
        "--reason",
        "Test zweiter Lauf",
        "--commit",
        HOLDOUT_COMMIT,
    ]
    seconds = regold().main(again, manifest=manifest, draft_of=by_ci_draft, register=register, archive_sha256="0" * 64)
    assert seconds == 0
    assert len(register.read_text(encoding="utf-8").splitlines()) == 2


@pytest.mark.parametrize("case", ["ohne_v1", "out_daneben", "ohne_out"])
def test_regold_renews_a_holdout_only_beside_its_archived_old_gold_and_before_any_opening(
    case: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Abgewiesen wird vor der Registerzeile: ein falscher Aufruf ist keine Oeffnung."""
    testset, manifest = prepared_testset(tmp_path, "holdout")
    local, _ = counted_holdout_manifests(tmp_path, testset, manifest)
    plain = testset / vault().PLAIN_DIRNAME
    held = manifest.read_bytes()
    beside = local.read_bytes()
    gold = (plain / vault().PLAIN_GOLD).read_bytes()
    if case != "ohne_v1":
        (plain / vault().PLAIN_GOLD_V1).write_bytes(gold)
    out = plain / ("anderswo.jsonl" if case == "out_daneben" else vault().PLAIN_GOLD)
    argv = [
        "--part",
        "holdout",
        "--testset",
        str(testset),
        "--write-manifest",
        "--reason",
        "Test",
        "--commit",
        HOLDOUT_COMMIT,
    ]
    if case != "ohne_out":
        argv += ["--out", str(out)]
    register = tmp_path / "openings.jsonl"

    code = regold().main(
        argv, manifest=manifest, draft_of=by_ci_draft, register=register, archive_sha256="0" * 64, local=local
    )

    assert code == 2
    assert "--write-manifest" in capsys.readouterr().err
    assert not register.exists()
    assert manifest.read_bytes() == held
    assert local.read_bytes() == beside
    assert (plain / vault().PLAIN_GOLD).read_bytes() == gold
    assert not (plain / "anderswo.jsonl").exists()


def test_regold_of_a_holdout_needs_a_reason_and_writes_one_register_line_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    testset, manifest = prepared_testset(tmp_path, "holdout")
    register = tmp_path / "openings.jsonl"
    argv = ["--part", "holdout", "--testset", str(testset), "--count-only", "--commit", HOLDOUT_COMMIT]

    refused = regold().main(argv, manifest=manifest, draft_of=by_ci_draft, register=register, archive_sha256="0" * 64)
    assert refused == 2
    assert not register.exists()
    capsys.readouterr()

    code = regold().main(
        [*argv, "--reason", "Test Plan 04-24"],
        manifest=manifest,
        draft_of=by_ci_draft,
        register=register,
        archive_sha256="0" * 64,
    )

    said = capsys.readouterr()
    assert code == 0, said.err[-400:]
    records = [json.loads(line) for line in register.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1
    assert records[0]["reason"] == "Test Plan 04-24"
    assert records[0]["commit"] == HOLDOUT_COMMIT
    assert "old_equal=3/3" in said.out


def test_regold_writes_the_register_line_before_it_reads_a_holdout_file(tmp_path: Path) -> None:
    """Gegenkontrolle der Reihenfolge: auch ein Lauf, der an einer Datei scheitert, steht im Register."""
    testset, manifest = prepared_testset(tmp_path, "holdout")
    for path in (testset / vault().PLAIN_DIRNAME).glob("*.pdf"):
        path.unlink()
    register = tmp_path / "openings.jsonl"

    code = regold().main(
        [
            "--part",
            "holdout",
            "--testset",
            str(testset),
            "--count-only",
            "--reason",
            "Test",
            "--commit",
            HOLDOUT_COMMIT,
        ],
        manifest=manifest,
        draft_of=by_ci_draft,
        register=register,
        archive_sha256="0" * 64,
    )

    assert code == 2
    assert len(register.read_text(encoding="utf-8").splitlines()) == 1


def test_regold_calls_no_writer_and_names_no_guarded_name() -> None:
    source = REGOLD.read_text(encoding="utf-8")
    called = {
        node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
    }
    forbidden = {"write_document", "soffice_convert", "tesseract_pdf", "write_bytes", "unlink", "replace"}
    assert called & forbidden == set()
    assert plaintext_hits(source, list(vault().GUARDED_NAMES)) == 0
    # Seit Plan 04-31 auch nicht den Klartext-Ordner des Holdouts und seine Golddateien: der Weg
    # dorthin laeuft ueber plain_folder() des Tresors, und regold.py ruft ihn.
    assert plaintext_hits(source, list(vault().PLAIN_GUARDED)) == 0
    assert "plain_folder" in source
    # Positivkontrolle: die AST-Suche sieht einen Aufruf, wo er steht.
    probe = {
        node.func.attr
        for node in ast.walk(ast.parse("module.write_document(made, work)\n"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    assert probe == {"write_document"}


@pytest.mark.parametrize("commit", [None, "abc", "G" * 40, "4" * 39])
def test_regold_of_a_holdout_needs_a_commit_of_40_hex_before_any_opening(
    commit: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Hinweis 8 aus 04-SECURITY.md (Owner-Freigabe 25.12.2026): jede Oeffnung nennt ihren Stand."""
    testset, manifest = prepared_testset(tmp_path, "holdout")
    register = tmp_path / "openings.jsonl"
    argv = ["--part", "holdout", "--testset", str(testset), "--count-only", "--reason", "Test Plan 04-32"]
    if commit is not None:
        argv += ["--commit", commit]

    code = regold().main(argv, manifest=manifest, draft_of=by_ci_draft, register=register, archive_sha256="0" * 64)

    assert code == 2
    assert "--commit" in capsys.readouterr().err
    assert not register.exists()


def test_regold_of_a_holdout_without_its_plaintext_folder_refuses_before_any_register_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Plan 04-32: nach dem Loeschen nennt der Abbruch den Weg ueber das Siegel, und das Register bleibt leer.

    Gegenkontrolle: test_regold_writes_the_register_line_before_it_reads_a_holdout_file, dort liegt der
    Ordner (ohne Dokumente), und die Zeile entsteht.
    """
    testset, manifest = prepared_testset(tmp_path, "holdout")
    for path in sorted((testset / vault().PLAIN_DIRNAME).iterdir()):
        path.unlink()
    (testset / vault().PLAIN_DIRNAME).rmdir()
    register = tmp_path / "openings.jsonl"

    code = regold().main(
        [
            "--part",
            "holdout",
            "--testset",
            str(testset),
            "--count-only",
            "--reason",
            "Test",
            "--commit",
            HOLDOUT_COMMIT,
        ],
        manifest=manifest,
        draft_of=by_ci_draft,
        register=register,
        archive_sha256="0" * 64,
    )

    assert code == 2
    assert "--restore --into" in capsys.readouterr().err
    assert not register.exists()
