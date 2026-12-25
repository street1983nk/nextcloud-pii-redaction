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
import hashlib
import importlib.util
import json
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import REPO_ROOT

SYNTH = REPO_ROOT / "ci" / "corpus" / "synth.py"
BUILDER = REPO_ROOT / "ci" / "corpus" / "build_testset.py"
MANIFEST = REPO_ROOT / "ci" / "corpus" / "testset_manifest.json"
SAMPLING = REPO_ROOT / "ci" / "corpus" / "sampling.json"
SOURCES = REPO_ROOT / "ci" / "corpus" / "sources.json"
METRICS = REPO_ROOT / "ci" / "eval" / "metrics.py"
SEAL = REPO_ROOT / "ci" / "eval" / "seal_holdout.py"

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
def seal() -> ModuleType:
    return load("ci_eval_seal_holdout_of_testset", SEAL)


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


# -- the generator: the text tree, the gates and the two foreign tools --------------------------


def test_the_job_plan_meets_the_target_occupancy_of_the_stratification() -> None:
    """240 German documents, 168 of them in the development part, every cell as sampling.json says.

    Since plan 04-12 the generator builds three languages, so jobs() is asked for
    the German one by name; the English and the French plan are held in
    tests/test_build_testset_multilingual.py.
    """
    module = builder()
    plan = module.jobs("de")
    assert len(plan) == sampling()["per_language"]["de"]
    assert len({job.doc_id for job in plan}) == len(plan)
    assert sum(1 for job in plan if job.part == "development") == sampling()["development"]["per_language"]["de"]
    assert sum(1 for job in plan if job.part == "holdout") == sampling()["holdout"]["per_language"]["de"]
    for fmt in sampling()["formats"]:
        assert sum(1 for job in plan if job.fmt == fmt) == 60, fmt
    counted = {job.cell for job in plan}
    # 28 counted cells of the development part plus the four coarse cells of the holdout.
    assert len(counted) == 28 + 4
    assert sorted(set(module.target_occupancy(("de",)).values())) == [6, 18]


def test_the_text_tree_carries_gold_in_the_header_the_footnote_and_the_attachment_list() -> None:
    """T-04-25: a construction gold that forgets the header or the footnote is incomplete."""
    module = builder()
    made = _draft(module)
    offset = 0
    carried: dict[str, int] = {}
    for block in made.blocks:
        inside = sum(1 for mark in made.gold if offset <= mark.start < offset + len(block.text))
        carried[block.kind] = carried.get(block.kind, 0) + inside
        offset += len(block.text) + 1
    for kind in ("header", "footnote", "attachment", "table", "address"):
        assert carried.get(kind, 0) >= 1, (kind, carried)


def test_every_document_carries_at_least_the_floor_of_gold_spans_of_the_stratification() -> None:
    """A development cell of a foreign language sits exactly on the threshold (finding 1 of 04-08)."""
    module = builder()
    floor = sampling()["min_spans_per_document"]
    for job in module.jobs()[:12]:
        made = _draft(module, job)
        assert len(made.gold) >= floor, (job.doc_id, len(made.gold))


def test_every_trap_kind_of_the_plan_stands_in_every_document() -> None:
    module = builder()
    made = _draft(module)
    assert {mark.trap for mark in made.zones} == set(synth().TRAP_KINDS)
    assert {mark.target for mark in made.zones} <= set(metrics().TARGETS[:-1])


def test_every_gold_span_of_a_document_is_a_valid_metrics_span() -> None:
    """metrics.Span checks the form of every field; a wrong category never leaves this gate."""
    module = builder()
    made = _draft(module)
    spans = module.spans_of(made)
    assert len(spans) == len(made.gold)
    assert {span.category for span in spans} <= set(module.CATEGORIES)
    for span in spans:
        assert made.text[span.start : span.end] == span.text, span.category


def test_the_vocabulary_gate_names_a_word_that_stands_in_no_template() -> None:
    """Counter control of T-04-23: a sentence out of a source cannot pass the gate."""
    module = builder()
    foreign = module.foreign_words("Der Vorgang betrifft Sönke Hinrichsen aus Flintbek.", [])
    assert "Hinrichsen" in foreign
    assert "Flintbek" in foreign
    # And the other way round: a template sentence with its inserted values passes.
    made = _draft(module)
    inserted = [piece.insert.text for block in made.blocks for piece in block.pieces if piece.insert is not None]
    assert module.foreign_words(made.text, inserted) == ()


def test_the_vocabulary_gate_is_built_from_the_templates_and_not_from_the_output() -> None:
    """A vocabulary built out of the produced text would let every smuggled word allow itself."""
    module = builder()
    words = module.vocabulary()
    assert "vorgang" in words
    assert "hinrichsen" not in words
    assert len(words) > 100, len(words)


def test_the_verbatim_share_is_measured_and_not_assumed() -> None:
    module = builder()
    sentence = "Die Unterlagen wurden vollständig vorgelegt und in der Akte verzeichnet."
    assert module.verbatim_share(sentence, "egal was hier steht") == 0.0
    # Positive control: the same sentence inside the source really is counted.
    assert module.verbatim_share(sentence, f"Vorher. {sentence} Nachher.") == 1.0


def test_a_scan_page_carries_the_header_and_keeps_a_footnote_with_its_paragraph() -> None:
    """Measured on 19.12.2026: the PNG export of LibreOffice writes page one and nothing else."""
    module = builder()
    made = _draft(module)
    pages = module.pages_of(made.blocks, per_page=4)
    assert len(pages) > 1
    for page in pages:
        assert page[0].kind == "header"
    for page in pages:
        kinds = [block.kind for block in page]
        if "footnote" in kinds:
            assert kinds.index("footnote") > 1, kinds


def test_the_rtf_escape_protects_braces_and_spells_every_umlaut() -> None:
    module = builder()
    assert module.rtf_escape("a{b}c\\d") == "a\\{b\\}c\\\\d"
    assert module.rtf_escape("Straße") == "Stra\\u223?e"
    assert "\\u214?" in module.rtf_escape("Özdemir")


def test_the_generator_refuses_a_target_inside_the_repository() -> None:
    """T-04-24: a processed document never lands in the tree."""
    module = builder()
    with pytest.raises(module.Refused, match="Baum"):
        module.outside_repository(REPO_ROOT / "ci" / "corpus")
    outside = module.outside_repository(REPO_ROOT.parent / "pii-testset")
    assert REPO_ROOT not in outside.parents


def test_a_profile_that_cannot_be_removed_ends_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T-04-26: the LibreOffice profile can carry traces of the inserted people."""
    module = builder()
    profile = tmp_path / "profile"
    profile.mkdir()
    module._drop_profile(profile)
    assert not profile.exists()

    # Counter control: a removal that silently does nothing has to end the run.
    stayed = tmp_path / "stayed"
    stayed.mkdir()
    monkeypatch.setattr(module.shutil, "rmtree", lambda *_args, **_kwargs: None)
    with pytest.raises(module.Refused, match="Profil"):
        module._drop_profile(stayed)


def test_the_positive_control_fails_when_one_gold_span_is_missing() -> None:
    """A document whose gold cannot be found again is void, not something to patch up."""
    module = builder()
    made = _draft(module)
    assert module.control(made, made.text) == (True, len(made.gold), ())
    without = made.text.replace(made.gold[0].text, "")
    ok, found, missing = module.control(made, without)
    assert not ok
    assert found < len(made.gold)
    # The report names the category of what is missing and never its value.
    assert made.gold[0].category in missing
    assert made.gold[0].text not in " ".join(missing)


def test_the_structure_of_a_source_counts_its_shape_and_never_keeps_its_wording() -> None:
    module = builder()
    text = (
        "Erster Absatz mit genug Zeichen fuer die Zaehlung.\n\nZweiter Absatz, ebenfalls lang genug dafuer.\n\nAnlage 1"
    )
    shape = module.structure_of("de-test-01", text)
    assert shape.paragraphs == 2
    assert shape.has_attachments
    assert shape.origin == "real"
    # No field of the structure carries a sentence of the source.
    assert "Absatz" not in json.dumps(shape.__dict__ if hasattr(shape, "__dict__") else shape.source_id)


def test_a_doctype_without_a_public_source_is_marked_as_self_written() -> None:
    """Finding 3 of 04-08: the German source table has no ratsvorlage."""
    module = builder()
    shape = module.self_written_structure("ratsvorlage")
    assert shape.origin == "self_written"
    assert shape.source_id.startswith("self-written-")
    missing = sampling()["structure_source_coverage"]["doctypes_missing"]["de"]
    assert "ratsvorlage" in missing


def _draft(module: ModuleType, job: Any = None) -> Any:
    """One draft without touching a file: the first job of the plan unless another is named."""
    chosen = job or module.jobs()[0]
    shape = module.self_written_structure(chosen.doctype)
    return module.draft(chosen.doc_id, chosen.doctype, chosen.fmt, chosen.part, shape, frozenset())


# -- the gates around the test set (task 3) ------------------------------------------------------

HEX64: Final = re.compile(r"\A[0-9a-f]{64}\Z")
DOC_ID: Final = re.compile(r"\A(de|en|fr)-(dev|hol)-(pdf_text|pdf_scan|docx|odt)-[a-z_]+-\d{2}\Z")
SOURCE_ID: Final = re.compile(r"\A((de|en|fr)-[a-z0-9-]+|self-written-(de|en|fr)-[a-z_]+)\Z")
#: The endings a processed document of this generator carries; none of them may be in the tree.
DERIVED_SUFFIXES: Final = (".pdf", ".docx", ".odt")
#: The one folder under ci/corpus/ that is allowed to hold documents, and the only
#: reason it is: plan 04-16 checks in a small corpus for the fast CI run, built
#: exclusively on SELF WRITTEN structures, so its licence is the one of this
#: repository and no source document is in it. It is held by a size budget and a
#: licence entry per file (tests/test_ci_corpus_budget.py). For the test set of
#: this file the ban stays absolute: not one of its 380 documents may be in the
#: tree, under any name and in any folder.
CI_CORPUS_FOLDER: Final = "ci_corpus"


def manifest_findings(row: Mapping[str, Any]) -> list[str]:
    """Everything in a manifest line that is not a number, a flag or a word of a closed list.

    A gold value can only reach the manifest as a string that no rule here allows,
    or under a key that no rule here knows. The gate therefore works from the line
    backwards and never from the writer of the line.
    """
    module = builder()
    found: list[str] = []
    rules: dict[str, Any] = {
        "name": lambda value: isinstance(value, str) and value.startswith(str(row.get("doc_id"))),
        "doc_id": lambda value: isinstance(value, str) and DOC_ID.match(value) is not None,
        "sha256": lambda value: isinstance(value, str) and HEX64.match(value) is not None,
        "bytes": lambda value: isinstance(value, int) and value > 0,
        "part": lambda value: value in module.PARTS,
        "language": lambda value: value in metrics().LANGUAGES,
        "format": lambda value: value in metrics().FORMATS,
        "doctype": lambda value: value in metrics().DOCTYPES,
        "source_id": lambda value: isinstance(value, str) and SOURCE_ID.match(value) is not None,
        "structure_source": lambda value: value in ("real", "self_written"),
        "derivative_may_be_published": lambda value: isinstance(value, bool),
        "verbatim_share": lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
        "personal_data": lambda value: value in ("none", "officials_only"),
        "public": lambda value: isinstance(value, bool),
        "gold_spans": lambda value: isinstance(value, int) and value > 0,
        "gold_counts": lambda value: _counts_ok(value, module.CATEGORIES),
        "origin_counts": lambda value: _counts_ok(value, metrics().ORIGINS),
        "trap_counts": lambda value: _counts_ok(value, synth().TRAP_KINDS),
        "attempts": lambda value: isinstance(value, int) and value > 0,
    }
    for key, value in row.items():
        rule = rules.get(key)
        if rule is None:
            found.append(f"unknown key {key}")
        elif not rule(value):
            found.append(f"value of {key} does not hold its rule")
    found += [f"missing key {key}" for key in rules if key not in row]
    return found


def _counts_ok(value: Any, allowed: Sequence[str]) -> bool:
    if not isinstance(value, dict):
        return False
    return all(key in allowed and isinstance(count, int) and count > 0 for key, count in value.items())


def _tree_files() -> list[Path]:
    """Every file of the repository, without the folders that carry no source of this project."""
    skipped = {".git", "node_modules", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
    found: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if any(part in skipped for part in path.parts):
            continue
        if path.is_file():
            found.append(path)
    return found


def test_no_file_of_the_generator_lies_anywhere_in_the_tree() -> None:
    """T-04-24: a processed document never lands in the repository, and ci/corpus holds none."""
    names = {row["name"] for row in manifest()["files"]}
    assert names
    walked = _tree_files()
    # Positive control of the walk: it really did see the generator and its manifest.
    assert any(path.name == "build_testset.py" for path in walked)
    assert sorted(path.name for path in walked if path.name in names) == []
    corpus = REPO_ROOT / "ci" / "corpus"
    held = sorted(
        path.relative_to(corpus).as_posix()
        for path in corpus.rglob("*")
        if path.suffix in DERIVED_SUFFIXES and path.parent.name != CI_CORPUS_FOLDER
    )
    assert held == [], "ci/corpus/ holds a document outside the one folder of plan 04-16"
    # No dead right: the walk really sees documents under ci/corpus/, it just lets
    # exactly that one folder pass. Without this the carve out could grow into a
    # pattern that matches everything and nobody would notice.
    inside = [path for path in (corpus / CI_CORPUS_FOLDER).glob("*") if path.suffix in DERIVED_SUFFIXES]
    assert inside, "the exception names a folder without a single document"


def test_a_document_beside_the_allowed_folder_turns_the_gate_red(tmp_path: Path) -> None:
    """Counter control of the carve out: only ci/corpus/ci_corpus/ passes, nothing beside it."""
    corpus = tmp_path / "corpus"
    (corpus / CI_CORPUS_FOLDER).mkdir(parents=True)
    (corpus / CI_CORPUS_FOLDER / "allowed.pdf").write_bytes(b"a document of plan 04-16")
    (corpus / "smuggled.pdf").write_bytes(b"a document that found another way in")
    (corpus / "deeper").mkdir()
    (corpus / "deeper" / "also-smuggled.odt").write_bytes(b"and another one")
    held = sorted(
        path.relative_to(corpus).as_posix()
        for path in corpus.rglob("*")
        if path.suffix in DERIVED_SUFFIXES and path.parent.name != CI_CORPUS_FOLDER
    )
    assert held == ["deeper/also-smuggled.odt", "smuggled.pdf"]


def test_the_search_for_a_processed_document_does_find_one(tmp_path: Path) -> None:
    """Counter control of the walk above: it has to see a file that really is there."""
    planted = tmp_path / next(iter(sorted(row["name"] for row in manifest()["files"])))
    planted.write_bytes(b"not a real document")
    names = {row["name"] for row in manifest()["files"]}
    assert [path.name for path in tmp_path.rglob("*") if path.name in names] == [planted.name]


def test_the_gold_standard_is_not_in_the_tree() -> None:
    assert [str(path) for path in REPO_ROOT.rglob("gold.jsonl")] == []


def test_every_manifest_line_holds_the_closed_shape_and_carries_no_gold_text() -> None:
    for row in manifest()["files"]:
        assert manifest_findings(row) == [], row.get("doc_id")


def test_a_manifest_line_with_a_gold_text_turns_the_gate_red() -> None:
    """Counter control: a smuggled value and a smuggled key both have to be named."""
    row = dict(manifest()["files"][0])
    assert manifest_findings({**row, "gold_text": "Mueller-Luedenscheidt"}) == ["unknown key gold_text"]
    assert manifest_findings({**row, "source_id": "Mareike Juergensen"}) != []
    assert manifest_findings({**row, "gold_counts": {"PERSON": 1, "Mareike": 1}}) != []
    broken = dict(row)
    del broken["public"]
    assert "missing key public" in manifest_findings(broken)


def test_no_document_carries_person_related_data_and_public_follows_its_rule() -> None:
    """The derivation of the plan, recalculated line by line instead of trusted."""
    module = builder()
    for row in manifest()["files"]:
        assert row["personal_data"] != "contains", row["doc_id"]
        wanted = module._public(row["personal_data"], row["verbatim_share"], row["derivative_may_be_published"])
        assert row["public"] == wanted, row["doc_id"]


def test_a_line_with_a_forbidden_derivative_and_a_public_flag_turns_the_rule_red() -> None:
    """Counter control of the derivation: contains is never public, whatever else a line says."""
    module = builder()
    assert not module._public("contains", 0.0, True)
    assert not module._public("contains", 0.0, False)
    assert module._public("none", 0.0, False)
    assert module._public("officials_only", 0.42, True)
    assert not module._public("none", 0.42, False)


def test_every_line_carries_the_derivative_flag_of_its_own_source() -> None:
    """Task 3 item 4: the legal state of the source stands in the line of the derived file."""
    flags = {entry["id"]: entry["derivative_may_be_published"] for entry in sources()["documents"]}
    for row in manifest()["files"]:
        wanted = flags.get(row["source_id"], True)
        assert row["derivative_may_be_published"] == wanted, row["doc_id"]


def test_the_actual_occupancy_equals_the_target_occupancy_of_every_cell() -> None:
    """Since plan 04-12 the cell carries its language, and a cell that stayed empty says why.

    A cell is allowed to be empty only if the manifest names a measured reason for
    it (a missing language file of the text recognition, for instance). Half a
    cell is never allowed, and an empty cell without a reason is never allowed:
    cell_is_excused of the generator decides it, and its counter control stands in
    tests/test_build_testset_multilingual.py.
    """
    module = builder()
    rows = manifest()["files"]
    blocked = manifest()["blocked_cells"]
    is_now: dict[str, int] = {}
    for row in rows:
        cell = module.cell_of(row["part"], row["language"], row["format"], row["doctype"])
        is_now[cell] = is_now.get(cell, 0) + 1
    target = module.target_occupancy()
    short = [
        f"{cell}: ist {is_now.get(cell, 0)}, soll {held}"
        for cell, held in target.items()
        if not module.cell_is_excused(cell, is_now.get(cell, 0), held, blocked)
    ]
    assert short == []
    assert set(is_now) <= set(target)
    missing = sum(target[cell] for cell in blocked if cell in target)
    assert len(rows) + missing == sampling()["total"]


def test_every_document_of_the_manifest_holds_the_floor_of_gold_spans() -> None:
    floor = sampling()["min_spans_per_document"]
    thin = [row["doc_id"] for row in manifest()["files"] if row["gold_spans"] < floor]
    assert thin == []


def test_every_name_origin_carries_its_minimum_of_gold_spans() -> None:
    """The axis name_origin carries a minimum occupancy, never a document count (04-08)."""
    wanted = sampling()["min_spans_per_cell"]
    found: dict[str, int] = {}
    for row in manifest()["files"]:
        for origin, count in row["origin_counts"].items():
            found[origin] = found.get(origin, 0) + count
    assert sorted(found) == sorted(metrics().ORIGINS)
    thin = {origin: count for origin, count in found.items() if count < wanted}
    assert thin == {}


def test_every_trap_kind_is_counted_in_every_line() -> None:
    for row in manifest()["files"]:
        assert set(row["trap_counts"]) == set(synth().TRAP_KINDS), row["doc_id"]


def test_the_files_outside_the_tree_match_their_recorded_size_and_hash() -> None:
    """The measurement against the real files; it needs the test set and skips without it.

    The hash of a document is the hash of the build that wrote this manifest, not a
    fingerprint that any rebuild reproduces: LibreOffice stamps a creation time into
    every file it writes (measured on 19.12.2026 over two full builds, 0 of 240 files
    came out byte equal while every counted field of the manifest came out the same).
    A rebuild therefore rewrites the manifest, and a failure here means exactly that:
    the folder and the manifest come from two different builds.

    Only the rows of the development part are read (plan 04-29, T-04-14); the files of the
    sealed holdout are weighed when they are sealed (ci/eval/seal_holdout.py, sha256 of 120
    of 120), in the restore probe (plans 04-32 and 04-33) and in the gate run.
    """
    rows = rows_of("development")
    checked = 0
    for row in rows:
        path = _located(row)
        assert path.is_file(), row["name"]
        data = path.read_bytes()
        same = len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
        assert same, f"{row['name']} comes from another build; run ci/corpus/build_testset.py again"
        checked += 1
    assert checked == len(rows)


def test_a_document_is_located_only_in_the_documents_of_the_development_part(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-04-14 (plan 04-29): a row of the sealed holdout has no place a test may read."""
    (tmp_path / "documents").mkdir()
    monkeypatch.setenv("PII_TESTSET_DIR", str(tmp_path))
    development = {"name": "de-dev-pdf_text-bescheid-01.pdf", "part": "development"}
    holdout = {"name": "de-hol-pdf_text-bescheid-01.pdf", "part": "holdout"}

    assert _located(development) == tmp_path / "documents" / "de-dev-pdf_text-bescheid-01.pdf"
    with pytest.raises(AssertionError, match="development"):
        _located(holdout)


def test_the_gold_file_of_the_parts_names_only_the_development_part() -> None:
    assert PART_GOLD == {"development": ("gold.jsonl",)}


def _located(row: Mapping[str, Any]) -> Path:
    """Where a document of the development part lies: in documents/ of the test set.

    A row of the sealed holdout has no place here (plan 04-29, T-04-14).
    """
    assert str(row["part"]) == "development", f"{row['name']} is not of the development part"
    return _testset_dir() / "documents" / str(row["name"])


def _gold_lines() -> list[dict[str, Any]]:
    """Every line of the gold standard of the development part, and nothing of the sealed holdout.

    Since plan 04-29 (T-04-14) no test reads the plaintext or the gold of the holdout. The
    holdout is checked elsewhere: when it is sealed (ci/eval/seal_holdout.py, sha256 of 120 of
    120 files and gold of form 2), in the restore probe (plans 04-32 and 04-33) and in the gate
    run, each with its own key and its own register line.
    """
    where = _testset_dir() / "gold.jsonl"
    if not where.is_file():
        return []
    return [json.loads(line) for line in where.read_text(encoding="utf-8").splitlines() if line]


def test_the_gold_reader_takes_only_the_gold_of_the_development_part(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-04-14 (plan 04-29): beside the development gold lies the gold of the sealed holdout,
    and the reader of this module never takes it, not even when it is there."""
    sealed = seal()
    development = {"type": "gold", "doc_id": "de-dev-pdf_text-bescheid-01", "category": "PERSON"}
    holdout = {"type": "gold", "doc_id": "de-hol-pdf_text-bescheid-01", "category": "PERSON"}
    (tmp_path / "documents").mkdir()
    (tmp_path / "gold.jsonl").write_text(f"{json.dumps(development)}\n", encoding="utf-8", newline="\n")
    tmp_path.joinpath(sealed.vault().PLAIN_DIRNAME).mkdir()
    tmp_path.joinpath(sealed.vault().PLAIN_DIRNAME, sealed.vault().PLAIN_GOLD).write_text(
        f"{json.dumps(holdout)}\n", encoding="utf-8", newline="\n"
    )
    monkeypatch.setenv("PII_TESTSET_DIR", str(tmp_path))

    assert _gold_lines() == [development]


def test_the_gold_standard_beside_the_documents_names_every_document_of_the_manifest() -> None:
    """The gold of the development part against the development rows of the manifest.

    The sealed holdout is not read here (plan 04-29); see _gold_lines for where it is checked.
    """
    lines = _gold_lines()
    if not lines:
        pytest.skip("the gold standard lies beside the documents and is not here")
    rows = rows_of("development")
    spans = [line for line in lines if line["type"] == "gold"]
    zones = [line for line in lines if line["type"] == "zone"]
    assert {line["doc_id"] for line in spans} == {row["doc_id"] for row in rows}
    assert len(spans) == sum(row["gold_spans"] for row in rows)
    assert len(zones) == sum(sum(row["trap_counts"].values()) for row in rows)
    # The minimum of distinct artificial people per origin group (sampling.json).
    people: dict[str, set[str]] = {}
    for line in spans:
        if line["category"] == "PERSON":
            people.setdefault(line["origin"], set()).add(line["text"])
    wanted = sampling()["min_gold_persons_per_origin"]
    thin = {origin: len(held) for origin, held in people.items() if len(held) < wanted}
    assert thin == {}


def _testset_dir() -> Path:
    named = os.environ.get("PII_TESTSET_DIR")
    folder = Path(named) if named else REPO_ROOT.parent / "pii-testset"
    if not (folder / "documents").is_dir():
        pytest.skip("the test set lies outside the tree and is not here (ci/corpus/build_testset.py writes it)")
    return folder


# -- Gold der Form 2 je Teil (Plan 04-25) ------------------------------------------------------

#: Die Zaehlungen, die der Gold-Nachzug je Manifestzeile neu schreibt; sonst aendert sich nichts.
RENEWED_COUNTS: Final = ("gold_spans", "gold_counts", "origin_counts")
#: Fingerabdruck der 120 Holdout-Zeilen von testset_manifest.json vor Plan 04-25 (json mit
#: sort_keys, gemessen am 25.12.2026 auf 1a1d529); so standen sie bis zum Nachzug in Plan 04-26.
HOLDOUT_ROWS_BEFORE_GOLD_V2: Final = "9bb1a56cde246afc4b384e93e747b6cb4748653cd9358476d181db8358435344"
#: Derselbe Fingerabdruck nach dem Nachzug des Holdouts (Plan 04-26, regold --part holdout
#: --write-manifest am 25.12.2026, Registerzeile 11): nur gold_spans, gold_counts und
#: origin_counts sind neu, der Fingerabdruck ohne Zaehlungen darunter haelt das.
HOLDOUT_ROWS_AFTER_GOLD_V2: Final = "f411b9a289ddb95158c823fab39973bbcca9c51baeadc64295e5cd6b2fc430e9"
#: So viele Einsetzungen trug das Gold des Holdouts in der alten Form.
HOLDOUT_SPANS_BEFORE_GOLD_V2: Final = 2160
#: Dasselbe fuer die 280 Zeilen des Entwicklungsteils OHNE die drei Zaehlungen: sha256, Groesse,
#: Quelle und Rechtslage jeder Datei bleiben beim Nachzug unberuehrt (T-04-68).
DEVELOPMENT_ROWS_BEFORE_GOLD_V2: Final = "0a9739d036693c73e45b8cf3337261b977c56173781099addeeea30f1699b999"
#: Dasselbe fuer die 120 Holdout-Zeilen OHNE die drei Zaehlungen, gemessen am 25.12.2026 auf
#: 271bb90 (vor Plan 04-26, gleiche Rechnung wie oben; sie trifft dort HOLDOUT_ROWS_BEFORE_GOLD_V2).
#: Der Nachzug des Holdouts in Plan 04-26 darf nur die Zaehlungen bewegen, nie sha256 oder Groesse.
HOLDOUT_ROWS_WITHOUT_COUNTS: Final = "17d7b41c730e2f10685a6939ac73d7ca48394638eaa12eacb611f06d5bd234a1"
#: So viele Einsetzungen trug das Gold des Entwicklungsteils in der alten Form.
DEVELOPMENT_INSERTIONS: Final = 5040


def rows_digest(rows: Sequence[Mapping[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(list(rows), sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def rows_of(part: str) -> list[dict[str, Any]]:
    return [row for row in manifest()["files"] if row["part"] == part]


def test_the_holdout_rows_carry_the_counts_of_gold_of_form_two_since_plan_04_26() -> None:
    """Der Nachzug ist bewusst: der alte Fingerabdruck gilt nicht mehr, der neue steht fest."""
    rows = rows_of("holdout")

    assert len(rows) == 120
    assert rows_digest(rows) == HOLDOUT_ROWS_AFTER_GOLD_V2
    assert rows_digest(rows) != HOLDOUT_ROWS_BEFORE_GOLD_V2
    # Form 2 fuehrt jede Einsetzung und dazu Folgestellen: nie weniger Spannen als die alte Form.
    assert sum(int(row["gold_spans"]) for row in rows) > HOLDOUT_SPANS_BEFORE_GOLD_V2
    assert all(int(row["gold_spans"]) == sum(row["gold_counts"].values()) for row in rows)
    assert all(int(row["gold_spans"]) == sum(row["origin_counts"].values()) for row in rows)


def test_the_holdout_rows_keep_every_field_but_their_counts() -> None:
    """Haelt vor und nach dem Nachzug von Plan 04-26: sha256 und Groesse jeder Holdout-Datei bleiben."""
    rows = [{key: value for key, value in row.items() if key not in RENEWED_COUNTS} for row in rows_of("holdout")]

    assert len(rows) == 120
    assert all({"sha256", "bytes"} <= set(row) for row in rows)
    assert rows_digest(rows) == HOLDOUT_ROWS_WITHOUT_COUNTS


def test_the_development_rows_changed_only_in_their_counts() -> None:
    rows = [{key: value for key, value in row.items() if key not in RENEWED_COUNTS} for row in rows_of("development")]

    assert len(rows) == 280
    assert rows_digest(rows) == DEVELOPMENT_ROWS_BEFORE_GOLD_V2


def test_the_development_part_carries_gold_of_form_two_with_every_insertion() -> None:
    """Form 2 fuehrt jede Einsetzung und dazu Folgestellen: nie weniger Spannen als die alte Form."""
    rows = rows_of("development")

    assert sum(int(row["gold_spans"]) for row in rows) > DEVELOPMENT_INSERTIONS
    assert all(int(row["gold_spans"]) == sum(row["gold_counts"].values()) for row in rows)
    assert all(int(row["gold_spans"]) == sum(row["origin_counts"].values()) for row in rows)
    assert int(manifest()["gold_spans"]) == sum(int(row["gold_spans"]) for row in manifest()["files"])


#: Die Golddatei je Teil neben den Dokumenten, die ein Test lesen darf: nur der Entwicklungsteil.
#: Der versiegelte Holdout entfiel mit Plan 04-29 (T-04-14); geprueft wird er beim Siegeln
#: (ci/eval/seal_holdout.py, sha256 120 von 120 und Form 2), in der Wiederherstellungsprobe
#: (Plaene 04-32 und 04-33) und im Gate-Lauf.
PART_GOLD: Final = {"development": ("gold.jsonl",)}


@pytest.mark.parametrize("part", sorted(PART_GOLD))
def test_the_gold_file_of_each_part_fits_its_rows_of_the_manifest(part: str) -> None:
    """Je Teil: Zahl, Kategorien und Herkunft der Goldzeilen je Dokument gleich der Manifestzeile.

    Liest nur die Golddatei des Entwicklungsteils; den versiegelten Holdout liest kein Test
    (Plan 04-29, T-04-14, siehe PART_GOLD).
    """
    path = _testset_dir().joinpath(*PART_GOLD[part])
    if not path.is_file():
        pytest.skip("the gold file of this part lies beside the documents and is not here")
    found: dict[str, dict[str, dict[str, int]]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        held = json.loads(line)
        if held["type"] != "gold":
            continue
        counts = found.setdefault(str(held["doc_id"]), {"category": {}, "origin": {}})
        for key in ("category", "origin"):
            counts[key][held[key]] = counts[key].get(held[key], 0) + 1
    rows = {str(row["doc_id"]): row for row in rows_of(part)}

    assert set(found) == set(rows)
    for doc_id, counts in found.items():
        row = rows[doc_id]
        assert sum(counts["category"].values()) == int(row["gold_spans"]), doc_id
        assert counts["category"] == row["gold_counts"], doc_id
        assert counts["origin"] == row["origin_counts"], doc_id


def test_synth_the_ascii_initial_survives_a_letter_that_nfkd_leaves_standing() -> None:
    """Measured on 19.12.2026: a Vietnamese family name begins with U+0110 and broke the run."""
    module = synth()
    assert module.ascii_initial("Đặng") == "D"
    assert module.ascii_initial("Łukasz") == "L"
    assert module.ascii_initial("Özdemir") == "O"
    assert module.ascii_initial("Weißenfels") == "W"
    with pytest.raises(module.Refused, match="ASCII"):
        module.ascii_initial("...")


def test_synth_every_person_of_the_table_yields_an_insurance_number() -> None:
    """The counter control of the bug above: every single name of the table, not a sample."""
    module = synth()
    for row in module.name_table():
        letter = module.ascii_initial(row.value)
        assert letter.isascii(), row.value
        assert letter.isalpha(), row.value
        number = module.social_number(7, letter)
        assert module.social_number_valid(number), (row.value, number)


def test_synth_no_email_of_the_table_comes_out_without_a_local_part() -> None:
    module = synth()
    table = module.name_table()
    given = [row for row in table if row.kind == "given"]
    family = [row for row in table if row.kind == "family"]
    for at, row in enumerate(family):
        who = module.Person(given=given[at % len(given)].value, family=row.value, origin=row.group, salutation="Frau")
        mail = module.email(who, at)
        assert mail.split("@")[0], who
        assert mail.endswith(".example"), mail
