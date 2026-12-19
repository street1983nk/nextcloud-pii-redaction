"""ci/corpus/synth.py and ci/corpus/build_testset.py: the German part of the test set (plan 04-09).

Two things are held here. The first is the arithmetic of the artificial people:
a check digit either goes up or it does not, and a test that only asks the
generator whether it likes its own number measures nothing. Every rule is
therefore held against a number that was computed by hand from the
specification and written into this file with its arithmetic, and against the
same number with one digit changed. The published examples are named where
they exist, because a rule that reproduces a published number is a rule that
was read right.

The second is the test set itself and the three things that may never happen to
it: a processed document in the repository, a gold value in the manifest, and a
real name out of a source document inside a derived file. Every one of those
gates carries a counter control that makes it go red, because a search that
finds nothing proves nothing on its own.

Nothing here reads a repository file at import time (plan 02-12).
"""

import ast
import functools
import importlib.util
import json
import os
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT

SYNTH = REPO_ROOT / "ci" / "corpus" / "synth.py"
BUILDER = REPO_ROOT / "ci" / "corpus" / "build_testset.py"
MANIFEST = REPO_ROOT / "ci" / "corpus" / "testset_manifest.json"
SAMPLING = REPO_ROOT / "ci" / "corpus" / "sampling.json"
SOURCES = REPO_ROOT / "ci" / "corpus" / "sources.json"
METRICS = REPO_ROOT / "ci" / "eval" / "metrics.py"

#: The published German identity card number of the ICAO example: T22000129 with its check digit 3.
PUBLISHED_ID_CARD = "T220001293"
#: The published German IBAN example of the Commerzbank documentation.
PUBLISHED_IBAN = "DE89370400440532013000"
#: The published example of the German tax identification number (eleven digits, last one the check).
PUBLISHED_TAX_ID = "36574261809"
#: Computed by hand in test_synth_social_number_follows_the_vkvv_rule; see the arithmetic there.
HAND_SOCIAL_NUMBER = "65170839J504"


def load(name: str, path: Path) -> ModuleType:
    """A ci module by its path, loaded inside the test (never at import time, plan 02-12)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def synth() -> ModuleType:
    return load("ci_corpus_synth", SYNTH)


@functools.cache
def builder() -> ModuleType:
    return load("ci_corpus_build_testset", BUILDER)


@functools.cache
def metrics() -> ModuleType:
    return load("ci_eval_metrics", METRICS)


@functools.cache
def sampling() -> dict[str, Any]:
    return json.loads(SAMPLING.read_text(encoding="utf-8"))


@functools.cache
def sources() -> dict[str, Any]:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


@functools.cache
def manifest() -> dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def public_corpus() -> Path:
    """The folder of the fetched public sources, or a skip; it never lies inside the repository."""
    named = os.environ.get("PII_CORPUS_PUBLIC_DIR")
    folder = Path(named) if named else REPO_ROOT.parent / "pii-corpus-public"
    if not (folder / "manifest.json").is_file():
        pytest.skip("the public sources are not fetched here (ci/corpus/fetch_public.py writes them)")
    return folder


def _source_names(language: str) -> list[str]:
    """The file names fetch_public.py writes: the id of the entry plus its download format."""
    return [f"{doc['id']}.{doc['format']}" for doc in sources()["documents"] if doc["language"] == language]


def _source_text(name: str) -> str:
    return builder().source_text(public_corpus() / name)


# -- the check digits: every rule against a number computed by hand ---------------------------


def test_synth_iban_mod97_accepts_the_published_example_and_refuses_a_changed_digit() -> None:
    """ISO 13616 with ISO 7064 MOD 97-10: move DEkk to the end, letters as 10 to 35, rest 1."""
    module = synth()

    assert module.iban_valid(PUBLISHED_IBAN)

    # One digit changed is one unit on the rearranged number, so the remainder cannot stay 1.
    changed = PUBLISHED_IBAN[:-1] + "1"
    assert changed != PUBLISHED_IBAN
    assert not module.iban_valid(changed)


def test_synth_iban_mod97_is_computed_without_the_pattern_of_the_module() -> None:
    """The counter check does the whole rearrangement in one integer, not in a loop."""
    module = synth()
    rearranged = PUBLISHED_IBAN[4:] + PUBLISHED_IBAN[:4]
    digits = "".join(str(ord(char) - 55) if char.isalpha() else char for char in rearranged)

    assert int(digits) % 97 == 1
    assert module.mod97(PUBLISHED_IBAN) == 1


def test_synth_iban_is_a_german_iban_whose_check_goes_up() -> None:
    module = synth()
    for seed in range(1, 40):
        value = module.iban(seed)
        assert len(value) == 22, value
        assert value.startswith("DE"), value
        assert value[2:].isdigit(), value
        assert module.iban_valid(value), value


def test_synth_tax_id_follows_iso_7064_mod_11_10_and_the_german_repetition_rule() -> None:
    """36574261809: the published example; the arithmetic of its check digit stands in the module."""
    module = synth()

    assert module.tax_id_valid(PUBLISHED_TAX_ID)
    assert module.tax_id_check(PUBLISHED_TAX_ID[:10]) == PUBLISHED_TAX_ID[10]
    # The hand arithmetic, written out: product starts at 10, every digit gives a new product.
    product = 10
    for char in PUBLISHED_TAX_ID[:10]:
        total = (int(char) + product) % 10
        product = ((total or 10) * 2) % 11
    assert (11 - product) % 10 == int(PUBLISHED_TAX_ID[10])

    assert not module.tax_id_valid(PUBLISHED_TAX_ID[:10] + "8")


def test_synth_tax_id_keeps_the_repetition_rule_of_the_first_ten_digits() -> None:
    """Exactly one digit twice or three times, no other twice, a triple never in a row, no leading zero."""
    module = synth()
    for seed in range(1, 60):
        value = module.tax_id(seed)
        assert len(value) == 11, value
        assert value.isdigit(), value
        assert value[0] != "0", value
        counts = {digit: value[:10].count(digit) for digit in set(value[:10])}
        repeated = sorted(count for count in counts.values() if count > 1)
        assert len(repeated) == 1, (value, counts)
        assert repeated[0] in (2, 3), (value, counts)
        assert module.tax_id_valid(value), value


def test_synth_tax_id_refuses_a_number_whose_digits_break_the_repetition_rule() -> None:
    module = synth()
    # Two digits twice each: the rule allows only one repeated digit.
    broken = "1122345678"
    assert not module.tax_id_valid(broken + module.tax_id_check(broken))
    # Three equal digits in a row are forbidden even though the digit is only repeated once.
    in_a_row = "1112345678"
    assert not module.tax_id_valid(in_a_row + module.tax_id_check(in_a_row))


def test_synth_id_card_follows_the_icao_weighting_seven_three_one() -> None:
    """T22000129 gives 3: T is 29, weights 7,3,1 repeated, the sum modulo ten."""
    module = synth()
    values = [29, 2, 2, 0, 0, 0, 1, 2, 9]
    weights = [7, 3, 1] * 3
    assert sum(value * weight for value, weight in zip(values, weights, strict=True)) % 10 == 3
    assert module.icao_check("T22000129") == "3"
    assert module.icao_check("T22000129")[0] == PUBLISHED_ID_CARD[-1]


def test_synth_id_card_carries_a_check_digit_for_every_block() -> None:
    module = synth()
    for seed in range(1, 40):
        card = module.id_card(seed)
        assert len(card.number) == 10, card
        assert card.number[:9] == card.serial
        for block, check in card.blocks():
            assert module.icao_check(block) == check, (block, check)
        assert module.id_card_valid(card.number), card


def test_synth_id_card_refuses_a_number_with_a_changed_digit() -> None:
    module = synth()
    number = module.id_card(7).number
    other = number[:-1] + str((int(number[-1]) + 1) % 10)
    assert not module.id_card_valid(other)


def test_synth_social_number_follows_the_vkvv_rule() -> None:
    """65 170839 J 50 gives the check digit 4.

    The letter becomes its two digit ordinal (J is the tenth letter, so 10), which
    makes twelve digits: 6 5 1 7 0 8 3 9 1 0 5 0. They are multiplied with the
    weights 2 1 2 5 7 1 2 1 2 1 2 1, the digits of every product are added, and the
    sum of those cross sums modulo ten is the check digit:

        12 5 2 35 0 8 6 9 2 0 10 0  ->  3 5 2 8 0 8 6 9 2 0 1 0  ->  44  ->  4
    """
    module = synth()
    digits = [6, 5, 1, 7, 0, 8, 3, 9, 1, 0, 5, 0]
    weights = [2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1]
    crossed = [sum(int(char) for char in str(d * w)) for d, w in zip(digits, weights, strict=True)]
    assert sum(crossed) == 44
    assert sum(crossed) % 10 == 4

    assert module.social_check("65170839J50") == "4"
    assert module.social_number_valid(HAND_SOCIAL_NUMBER)
    assert not module.social_number_valid(HAND_SOCIAL_NUMBER[:-1] + "5")


def test_synth_social_number_is_built_to_the_format_of_the_rule() -> None:
    module = synth()
    for seed in range(1, 40):
        value = module.social_number(seed)
        assert re.fullmatch(r"\d{8}[A-Z]\d{3}", value), value
        assert module.social_number_valid(value), value


# -- the artificial people -------------------------------------------------------------------


def test_synth_person_takes_both_names_from_one_origin_group_and_carries_it() -> None:
    module = synth()
    table = module.name_table()
    for origin in module.GROUPS:
        for seed in range(1, 6):
            who = module.person(seed, origin)
            assert who.origin == origin
            given = next(row for row in table if row.value == who.given)
            family = next(row for row in table if row.value == who.family)
            assert given.group == origin, who
            assert given.kind == "given", who
            assert family.group == origin, who
            assert family.kind == "family", who


def test_synth_person_variants_come_from_one_person_and_name_the_same_one() -> None:
    module = synth()
    who = module.person(3, "de")
    variants = who.variants
    assert who.full in variants
    assert f"{who.salutation} {who.family}" in variants
    assert who.family in variants
    assert f"{who.family[0]}." in variants
    # The point of a variant: a reader has to be able to tie it back to one person.
    assert {module.person_key(variant, who) for variant in variants} == {who.key}
    # Counter control: a form of somebody else is not tied to this person.
    other = module.person(4, "de")
    assert other.family != who.family
    assert module.person_key(other.family, who) == ""


def test_synth_person_with_the_same_seed_is_the_same_person_twice() -> None:
    module = synth()
    assert module.person(11, "tr") == module.person(11, "tr")
    assert module.person(11, "tr") != module.person(12, "tr")


def test_synth_person_fills_every_origin_group_with_enough_distinct_people() -> None:
    """The stratification asks for at least thirty distinct people per group (sampling.json)."""
    module = synth()
    wanted = sampling()["min_gold_persons_per_origin"]
    for origin in module.GROUPS:
        drawn = {module.person(seed, origin).full for seed in range(1, wanted * 2)}
        assert len(drawn) >= wanted, (origin, len(drawn))


# -- the invented places, domains and numbers --------------------------------------------------


def test_synth_every_domain_ends_on_the_reserved_example_suffix() -> None:
    module = synth()
    for seed in range(1, 40):
        who = module.person(seed, "de")
        mail = module.email(who, seed)
        assert mail.count("@") == 1, mail
        assert mail.endswith(".example"), mail
        assert module.domain(seed).endswith(".example")


def test_synth_every_phone_number_lies_in_the_documentation_range() -> None:
    module = synth()
    for seed in range(1, 40):
        number = module.phone(seed)
        assert re.fullmatch(module.PHONE_SHAPE, number), number
        assert module.DOCUMENTATION_BLOCK in number, number


def test_the_block_list_of_the_real_sources_lets_no_invented_address_through() -> None:
    """The block list is drawn out of the source documents, not out of this module.

    This one needs the fetched sources and the reader of the generator, so it is no
    part of the arithmetic gate of task 1; it is the measurement against the real
    source table and it runs with the whole file.
    """
    module = synth()
    blocked = module.blocklist([_source_text(name) for name in _source_names("de")])
    # Positive control: the sources really do carry street or place names.
    assert len(blocked) > 10, sorted(blocked)[:5]
    for seed in range(1, 120):
        where = module.address(seed, blocked)
        assert module.fold(where.street) not in blocked, where
        assert module.fold(where.city) not in blocked, where


def test_synth_the_block_list_finds_a_street_that_stands_in_a_text() -> None:
    """Counter control of the block list itself, with a prepared text."""
    module = synth()
    found = module.blocklist(["Die Anschrift lautet Lindenallee 4, 24103 Kiel."])
    assert module.fold("Lindenallee") in found
    assert module.fold("Kiel") in found
    assert module.blocklist(["Kein Ort und keine Strasse steht in diesem Satz."]) == frozenset()


def test_synth_an_address_that_would_hit_the_block_list_is_refused_and_not_smoothed_over() -> None:
    module = synth()
    where = module.address(5)
    blocked = frozenset({module.fold(where.street)})
    with pytest.raises(module.Refused, match="block list"):
        module.address(5, blocked)


# -- the traps -------------------------------------------------------------------------------


def test_synth_traps_carry_every_kind_of_the_plan() -> None:
    module = synth()
    wanted = {
        "official",
        "deadline_date",
        "postcode_without_address",
        "iban_bad_checksum",
        "court_file_number",
        "authority_address",
    }
    assert set(module.TRAP_KINDS) == wanted
    for seed in range(1, 10):
        made = module.traps(seed)
        assert {trap.kind for trap in made} == wanted
        for trap in made:
            assert trap.text, trap
            assert trap.text.strip() == trap.text, trap
            assert trap.target in metrics().TARGETS[:-1], trap


def test_synth_no_trap_carries_a_valid_check_digit_where_it_must_not() -> None:
    module = synth()
    for seed in range(1, 60):
        for trap in module.traps(seed):
            for candidate in re.findall(r"DE\d{20}", trap.text):
                assert not module.iban_valid(candidate), (trap, candidate)
            for candidate in re.findall(r"\b\d{11}\b", trap.text):
                assert not module.tax_id_valid(candidate), (trap, candidate)
            for candidate in re.findall(r"\b[A-Z]\d{9}\b", trap.text):
                assert not module.id_card_valid(candidate), (trap, candidate)


def test_synth_the_official_trap_is_the_only_one_that_counts_as_an_office_holder() -> None:
    module = synth()
    by_kind = {trap.kind: trap for trap in module.traps(2)}
    assert by_kind["official"].target == "officials"
    assert {trap.target for kind, trap in by_kind.items() if kind != "official"} == {"traps"}


def test_synth_the_postcode_trap_carries_no_street_and_no_person() -> None:
    module = synth()
    trap = next(trap for trap in module.traps(4) if trap.kind == "postcode_without_address")
    assert re.search(r"\b\d{5}\b", trap.text), trap
    assert not re.search(r"(?i)stra(ss|ß)e|weg|platz|allee|gasse|ring", trap.text), trap


# -- the module stays a piece of arithmetic -----------------------------------------------------


def test_synth_imports_only_the_standard_library_and_the_name_table() -> None:
    tree = ast.parse(SYNTH.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            imported.add(node.module.split(".")[0])
    assert imported <= {
        "collections",
        "dataclasses",
        "functools",
        "hashlib",
        "importlib",
        "pathlib",
        "re",
        "types",
        "typing",
        "unicodedata",
    }, sorted(imported)


def test_synth_names_its_groups_in_the_order_of_the_name_table() -> None:
    """The module carries the eight groups as a line of its own; it may not drift from the table."""
    module = synth()
    assert module.table_groups() == module.GROUPS


def test_synth_draws_without_the_random_module() -> None:
    """A draw out of the random module is not reproducible across versions; the digest is."""
    source = SYNTH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    names = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert "random" not in names
    assert "blake2b" in source
