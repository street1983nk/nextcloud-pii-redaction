"""ci/corpus/name_origins.csv and its loader, the name ground of the test set (plan 04-04).

The recall by name origin is only a measurement when every name line carries
where it comes from. The table therefore holds one row per name part with its
group, kind, source, licence, difficulty and derivation, and the loader is the
gate: a row without a source, an unknown group, an unknown difficulty or a
group that falls under the occupancy rule is an error, never a silent pass.

Two positive controls stand beside every gate: the real table loads, and a
copy of it with exactly one field spoiled does not.
"""

import functools
import importlib.util
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT

TABLE = REPO_ROOT / "ci" / "corpus" / "name_origins.csv"


@functools.cache
def names() -> ModuleType:
    """ci/corpus/names.py as a module, loaded inside the test (never at import, plan 02-12)."""
    spec = importlib.util.spec_from_file_location("ci_corpus_names", REPO_ROOT / "ci" / "corpus" / "names.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows() -> tuple[Any, ...]:
    return names().load()


def spoiled(target: Path, old: str, new: str, *, count: int = 1) -> Path:
    """The real table with one replacement, written next to the test."""
    text = TABLE.read_text(encoding="utf-8")
    assert text.count(old) >= count, old
    target.write_text(text.replace(old, new, count), encoding="utf-8")
    return target


# -- the table itself ----------------------------------------------------------------


def test_the_comment_block_names_source_licence_and_retrieval_date() -> None:
    head = "".join(line for line in TABLE.read_text(encoding="utf-8").splitlines(keepends=True) if line.startswith("#"))
    assert "10.1038/s41597-025-06153-8" in head
    assert "10.17605/OSF.IO/YD5QV" in head
    assert "CC-BY-4.0" in head
    assert "CC0-1.0" in head
    assert "18.12.2026" in head


def test_load_gives_every_mandatory_field() -> None:
    for row in rows():
        for field in ("group", "kind", "value", "source", "licence", "difficulty", "derivation"):
            assert getattr(row, field), (field, row)


def test_groups_are_the_eight_keys_in_a_fixed_order() -> None:
    assert names().groups() == ("de", "tr", "ar_latin", "pl", "ru_latin", "vi", "it", "fr")


def test_every_row_sits_in_one_of_the_eight_groups() -> None:
    assert {row.group for row in rows()} == set(names().groups())


def test_every_group_carries_thirty_given_and_thirty_family_names() -> None:
    counted = Counter((row.group, row.kind) for row in rows())
    for group in names().groups():
        assert counted[(group, "given")] >= 30, (group, counted[(group, "given")])
        assert counted[(group, "family")] >= 30, (group, counted[(group, "family")])


def test_every_group_carries_three_rows_that_are_not_plain() -> None:
    counted = Counter(row.group for row in rows() if row.difficulty != "plain")
    for group in names().groups():
        assert counted[group] >= 3, (group, counted[group])


def test_the_german_group_carries_all_seven_difficulties() -> None:
    assert {row.difficulty for row in rows() if row.group == "de"} == set(names().DIFFICULTIES)


def test_no_value_appears_twice_across_the_whole_table() -> None:
    values = [row.value for row in rows()]
    assert len(values) == len(set(values)), [v for v, n in Counter(values).items() if n > 1]


def test_values_hold_only_letters_hyphen_apostrophe_dot_and_space() -> None:
    for row in rows():
        for char in row.value:
            assert char.isalpha() or char in "-'. ", (char, row.value)


def test_every_source_names_wikidata_or_the_study() -> None:
    for row in rows():
        for part in row.source.split("+"):
            assert part.startswith(("wikidata:Q", "osf:yd5qv#")), row


def test_every_licence_allows_reuse() -> None:
    assert {row.licence for row in rows()} <= {"CC-BY-4.0", "CC0-1.0"}


def test_a_derived_value_names_what_it_was_built_from() -> None:
    derived = [row for row in rows() if row.derivation != "verbatim"]
    assert derived
    for row in derived:
        assert row.derivation.split(":", 1)[1], row


# -- the gates of the loader, each with its counter control ---------------------------


def test_the_real_table_loads() -> None:
    assert names().load(TABLE) == names().load()
    assert len(names().load(TABLE)) >= 400


def test_a_row_without_a_source_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "no-source.csv", ",wikidata:Q1348074,CC0-1.0,", ",,CC0-1.0,")
    with pytest.raises(ValueError, match="source"):
        names().load(table)


def test_a_row_without_a_licence_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "no-licence.csv", ",wikidata:Q1348074,CC0-1.0,", ",wikidata:Q1348074,,")
    with pytest.raises(ValueError, match="licence"):
        names().load(table)


def test_an_unknown_licence_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "bad-licence.csv", ",wikidata:Q1348074,CC0-1.0,", ",wikidata:Q1348074,CC-BY-NC,")
    with pytest.raises(ValueError, match="licence"):
        names().load(table)


def test_an_unknown_group_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "bad-group.csv", "de,family,Koch,", "dach,family,Koch,")
    with pytest.raises(ValueError, match="group"):
        names().load(table)


def test_an_unknown_kind_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "bad-kind.csv", "de,family,Koch,", "de,surname,Koch,")
    with pytest.raises(ValueError, match="kind"):
        names().load(table)


def test_an_unknown_difficulty_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "bad-difficulty.csv", ",CC0-1.0,homonym,verbatim,", ",CC0-1.0,tricky,verbatim,")
    with pytest.raises(ValueError, match="difficulty"):
        names().load(table)


def test_an_unknown_derivation_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "bad-derivation.csv", ",CC0-1.0,homonym,verbatim,", ",CC0-1.0,homonym,guessed,")
    with pytest.raises(ValueError, match="derivation"):
        names().load(table)


def test_a_value_that_appears_twice_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "twice.csv", "de,family,Koch,", "de,family,Bauer,")
    with pytest.raises(ValueError, match=r"twice|Bauer"):
        names().load(table)


def test_a_value_with_a_digit_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "digit.csv", "de,family,Koch,", "de,family,Koch2,")
    with pytest.raises(ValueError, match="Koch2"):
        names().load(table)


def test_a_group_with_twenty_nine_family_names_is_an_error(tmp_path: Path) -> None:
    """The counter control of the occupancy rule: one row short and the table is refused."""
    lines = TABLE.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if line.startswith("#") or not line.startswith("vi,family,")]
    family = [line for line in lines if line.startswith("vi,family,")]
    assert len(family) > 29
    table = tmp_path / "short.csv"
    table.write_text("".join([*kept, *family[:29]]), encoding="utf-8")
    with pytest.raises(ValueError, match="vi"):
        names().load(table)


def test_a_missing_column_is_an_error(tmp_path: Path) -> None:
    table = spoiled(tmp_path / "header.csv", "group,kind,value", "group,kind,name", count=1)
    with pytest.raises(ValueError, match=r"header|value"):
        names().load(table)


# -- drawing -------------------------------------------------------------------------


def test_draw_is_the_same_twice_with_the_same_seed() -> None:
    first = names().draw("tr", 12, 4711)
    second = names().draw("tr", 12, 4711)
    assert first == second
    assert len(first) == 12


def test_draw_differs_with_another_seed() -> None:
    assert names().draw("pl", 20, 1) != names().draw("pl", 20, 2)


def test_draw_takes_without_replacement() -> None:
    drawn = names().draw("it", 30, 99)
    assert len({row.value for row in drawn}) == 30


def test_draw_stays_inside_the_group_and_can_pick_a_kind() -> None:
    assert {row.group for row in names().draw("vi", 10, 7)} == {"vi"}
    assert {row.kind for row in names().draw("vi", 10, 7, kind="family")} == {"family"}


def test_draw_over_all_groups_repeats_no_value() -> None:
    drawn = [row.value for group in names().groups() for row in names().draw(group, 30, 2026)]
    assert len(drawn) == len(set(drawn))


def test_draw_rejects_more_than_the_group_holds() -> None:
    with pytest.raises(ValueError, match="ar_latin"):
        names().draw("ar_latin", 10_000, 1)


def test_draw_rejects_an_unknown_group() -> None:
    with pytest.raises(ValueError, match="group"):
        names().draw("dach", 5, 1)
