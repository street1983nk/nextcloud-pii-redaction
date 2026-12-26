"""ci/corpus: the English and the French part of the test set (plan 04-12).

The German part of plan 04-09 proved the construction. This file holds the two
things that a second language can get wrong and a translation always gets
wrong.

The first is the arithmetic again, now in three more identifier systems. A
check digit either goes up or it does not, so every rule is held against a
number computed by hand out of the specification, with the arithmetic written
into the test, and against the same number with one digit changed. Where a
system carries no check digit at all (the National Insurance Number does not),
the rule is a rule about its shape and its forbidden prefixes, and it is held
against every value the generator really produces, never against a sample.

The second is the language itself. An English decision that carries a German
tax identification number, a French letter that carries the word Strasse, or a
French text whose accents were washed into ASCII is a document about our
translation and not about the language it claims to be. Every one of those
three gates therefore works from the produced text backwards and carries a
counter control that makes it go red.

Nothing here reads a repository file at import time (plan 02-12).
"""

import functools
import importlib.util
import json
import os
import re
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import REPO_ROOT

SYNTH: Final = REPO_ROOT / "ci" / "corpus" / "synth.py"
BUILDER: Final = REPO_ROOT / "ci" / "corpus" / "build_testset.py"
MANIFEST: Final = REPO_ROOT / "ci" / "corpus" / "testset_manifest.json"
SAMPLING: Final = REPO_ROOT / "ci" / "corpus" / "sampling.json"
SOURCES: Final = REPO_ROOT / "ci" / "corpus" / "sources.json"
METRICS: Final = REPO_ROOT / "ci" / "eval" / "metrics.py"
SEAL: Final = REPO_ROOT / "ci" / "eval" / "seal_holdout.py"

#: The published ISO 13616 example of a British IBAN.
PUBLISHED_IBAN_GB: Final = "GB82WEST12345698765432"
#: The published ISO 13616 example of an Irish IBAN.
PUBLISHED_IBAN_IE: Final = "IE29AIBK93115212345678"
#: The published ISO 13616 example of a French IBAN.
PUBLISHED_IBAN_FR: Final = "FR1420041010050500013M02606"
#: Computed by hand in test_synth_nir_key_is_the_complement_of_the_remainder_modulo_97.
HAND_NIR: Final = "1851275116001"
HAND_NIR_KEY: Final = "74"
#: Computed by hand in test_synth_siret_passes_the_luhn_check_of_fourteen_digits.
HAND_SIRET_BODY: Final = "1234567890123"
HAND_SIRET_CHECK: Final = "7"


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
    return load("ci_corpus_synth_intl", SYNTH)


@functools.cache
def builder() -> ModuleType:
    return load("ci_corpus_build_testset_intl", BUILDER)


@functools.cache
def metrics() -> ModuleType:
    return load("ci_eval_metrics_intl", METRICS)


@functools.cache
def sampling() -> dict[str, Any]:
    return json.loads(SAMPLING.read_text(encoding="utf-8"))


@functools.cache
def sources() -> dict[str, Any]:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


@functools.cache
def manifest() -> dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def set_folder() -> Path:
    """The folder outside the tree, or a skip; it never lies inside the repository."""
    named = os.environ.get("PII_TESTSET_DIR")
    folder = Path(named) if named else REPO_ROOT.parent / "pii-testset"
    if not (folder / "documents").is_dir():
        pytest.skip("the test set lies outside the tree and is not here (ci/corpus/build_testset.py writes it)")
    return folder


def _records_of(where: Path) -> list[dict[str, Any]]:
    if not where.is_file():
        return []
    return [json.loads(line) for line in where.read_text(encoding="utf-8").splitlines() if line]


def gold_records() -> list[dict[str, Any]]:
    """Every line of the gold standard of the development part, and nothing of the sealed holdout.

    Since plan 04-29 (T-04-14) no test reads the plaintext or the gold of the holdout. It is
    checked when it is sealed (ci/eval/seal_holdout.py, sha256 of 120 of 120 files and gold of
    form 2), in the restore probe (plans 04-32 and 04-33) and in the gate run.
    """
    return _records_of(set_folder() / "gold.jsonl")


def old_form_records() -> list[dict[str, Any]]:
    """The development gold in the old form: gold.v1.jsonl where it lies (since plan 04-25
    gold.jsonl carries form 2), else gold.jsonl of a freshly built, unseparated set."""
    archived = set_folder() / "gold.v1.jsonl"
    return _records_of(archived if archived.is_file() else set_folder() / "gold.jsonl")


def _tiny_testset(folder: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A test set in tmp_path: development gold of form 2, its old form, and gold of a holdout."""
    sealed = load("ci_eval_seal_holdout_intl", SEAL)
    development = {"type": "gold", "doc_id": "de-dev-pdf_text-bescheid-01", "language": "de", "form": 2}
    old_form = {"type": "gold", "doc_id": "de-dev-pdf_text-bescheid-01", "language": "de"}
    holdout = {"type": "gold", "doc_id": "de-hol-pdf_text-bescheid-01", "language": "de"}
    (folder / "documents").mkdir()
    (folder / "gold.jsonl").write_text(f"{json.dumps(development)}\n", encoding="utf-8", newline="\n")
    (folder / "gold.v1.jsonl").write_text(f"{json.dumps(old_form)}\n", encoding="utf-8", newline="\n")
    folder.joinpath(sealed.vault().PLAIN_DIRNAME).mkdir()
    folder.joinpath(sealed.vault().PLAIN_DIRNAME, sealed.vault().PLAIN_GOLD).write_text(
        f"{json.dumps(holdout)}\n", encoding="utf-8", newline="\n"
    )
    return development, old_form, holdout


def test_the_gold_records_are_those_of_the_development_part_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-04-14 (plan 04-29): the gold of the sealed holdout beside it is never taken."""
    development, _, _ = _tiny_testset(tmp_path)
    monkeypatch.setenv("PII_TESTSET_DIR", str(tmp_path))

    assert gold_records() == [development]


def test_the_old_form_of_the_development_gold_is_read_where_it_lies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """gold.jsonl carries form 2 since plan 04-25; the regression of 04-09 means the old form."""
    development, old_form, _ = _tiny_testset(tmp_path)
    monkeypatch.setenv("PII_TESTSET_DIR", str(tmp_path))

    assert old_form_records() == [old_form]
    (tmp_path / "gold.v1.jsonl").unlink()
    assert old_form_records() == [development]


def public_corpus() -> Path:
    """The folder of the fetched public sources, or a skip."""
    named = os.environ.get("PII_CORPUS_PUBLIC_DIR")
    folder = Path(named) if named else REPO_ROOT.parent / "pii-corpus-public"
    if not (folder / "manifest.json").is_file():
        pytest.skip("the public sources are not fetched here (ci/corpus/fetch_public.py writes them)")
    return folder


def one_draft(language: str, fmt: str = "pdf_text", doctype: str = "bescheid") -> Any:
    """One draft of a language without touching a single file."""
    module = builder()
    job = next(job for job in module.jobs(language) if job.fmt == fmt and job.doctype == doctype)
    shape = module.self_written_structure(doctype, language)
    return module.draft(job.doc_id, doctype, fmt, job.part, shape, frozenset(), 0, language)


def inserted_of(made: Any) -> list[str]:
    """Every value the generator put into the draft; the gates strip them before they look."""
    return [piece.insert.text for block in made.blocks for piece in block.pieces if piece.insert is not None]


# -- the French social security number: a check digit modulo 97 -------------------------------


def test_synth_nir_key_is_the_complement_of_the_remainder_modulo_97() -> None:
    """The cle of a NIR is 97 minus the remainder of its thirteen digits modulo 97.

    Computed by hand for 1851275116001 (sex 1, year 85, month 12, department 75,
    commune 116, order 001):

        97 times 19085310474 equals 1851275115978
        1851275116001 minus 1851275115978 equals 23
        97 minus 23 equals 74

    The module computes it over one integer; the counter path below walks the
    digits one by one (Horner), so two ways of arithmetic meet in one number.
    """
    module = synth()

    assert module.nir_key(HAND_NIR) == HAND_NIR_KEY

    rest = 0
    for char in HAND_NIR:
        rest = (rest * 10 + int(char)) % 97
    assert rest == 23
    assert f"{97 - rest:02d}" == HAND_NIR_KEY


def test_synth_nir_refuses_a_number_with_a_changed_digit() -> None:
    """Counter control: one digit away from a valid NIR the check has to fall."""
    module = synth()
    good = HAND_NIR + HAND_NIR_KEY
    assert module.nir_valid(module.spaced_nir(good))
    broken = HAND_NIR[:-1] + str((int(HAND_NIR[-1]) + 1) % 10) + HAND_NIR_KEY
    assert not module.nir_valid(module.spaced_nir(broken))


def test_synth_nir_is_built_to_the_form_of_the_rule() -> None:
    """Thirteen digits plus the two digit key, printed in the groups a French form uses."""
    module = synth()
    for seed in range(40):
        value = module.nir(seed)
        assert re.fullmatch(r"[12] \d{2} \d{2} \d{2} \d{3} \d{3} \d{2}", value), value
        assert module.nir_valid(value), value
        digits = value.replace(" ", "")
        assert module.nir_key(digits[:13]) == digits[13:], value
        # Corsica carries 2A and 2B as a department and would need its own arithmetic.
        assert digits[5:7] not in ("2A", "2B"), value


# -- the National Insurance Number: a shape and its forbidden prefixes --------------------------


def test_synth_nino_holds_its_shape_and_its_allowed_prefixes() -> None:
    """Two prefix letters, six digits, one suffix letter out of A to D."""
    module = synth()
    for seed in range(60):
        value = module.nino(seed)
        assert re.fullmatch(module.NINO_SHAPE, value), value
        assert module.nino_valid(value), value


def test_synth_nino_never_carries_a_forbidden_prefix() -> None:
    """Not a sample: every value the generator really produces over a long run of seeds."""
    module = synth()
    seen: set[str] = set()
    for seed in range(400):
        prefix = module.nino(seed)[:2]
        seen.add(prefix)
        assert prefix[0] not in module.NINO_FIRST_FORBIDDEN, prefix
        assert prefix[1] not in module.NINO_SECOND_FORBIDDEN, prefix
        assert prefix not in module.NINO_FORBIDDEN_PREFIXES, prefix
    # Positive control of the loop above: it really saw more than one prefix.
    assert len(seen) > 5, sorted(seen)


def test_synth_nino_refuses_every_forbidden_shape() -> None:
    """Counter control: each single rule on its own has to make the check fall.

    Measured on 19.12.2026 while writing this test: the widely published example
    QQ123456C carries Q at the first place, and Q is one of the letters that is
    never issued there. The example is therefore deliberately not a number that
    could exist, and the rule of the specification refuses it. This test holds
    both: the rule accepts an issued prefix and refuses the famous example.
    """
    module = synth()
    assert module.nino_valid("AB 12 34 56 C")
    assert not module.nino_valid("QQ 12 34 56 C")  # the published example: Q is never issued first
    assert not module.nino_valid("DB 12 34 56 C")  # forbidden first letter
    assert not module.nino_valid("AO 12 34 56 C")  # forbidden second letter
    assert not module.nino_valid("BG 12 34 56 C")  # forbidden prefix as a whole
    assert not module.nino_valid("AB 12 34 56 E")  # suffix outside A to D
    assert not module.nino_valid("AB123456C")  # the printed form carries its spaces


# -- the IBAN of three more countries ----------------------------------------------------------


@pytest.mark.parametrize(
    ("published", "country"),
    [(PUBLISHED_IBAN_GB, "GB"), (PUBLISHED_IBAN_IE, "IE"), (PUBLISHED_IBAN_FR, "FR")],
)
def test_synth_iban_accepts_the_published_example_of_every_country(published: str, country: str) -> None:
    """ISO 13616: the published example of the country has to come out valid."""
    module = synth()
    assert published.startswith(country)
    assert len(published) == module.IBAN_LENGTHS[country]
    assert module.mod97(published) == 1
    assert module.iban_country_valid(published)


@pytest.mark.parametrize("published", [PUBLISHED_IBAN_GB, PUBLISHED_IBAN_IE, PUBLISHED_IBAN_FR])
def test_synth_iban_mod97_is_computed_without_the_pattern_of_the_module(published: str) -> None:
    """The module computes modulo 97 in pieces; the counter path uses one whole integer."""
    module = synth()
    rearranged = published[4:] + published[:4]
    spelled = "".join(str(ord(char) - 55) if char.isalpha() else char for char in rearranged)
    assert int(spelled) % 97 == 1
    assert module.mod97(published) == 1


@pytest.mark.parametrize("country", ["GB", "IE", "FR"])
def test_synth_iban_of_a_country_carries_a_check_that_goes_up(country: str) -> None:
    module = synth()
    for seed in range(30):
        value = module.iban_of(country, seed)
        assert value.startswith(country), value
        assert len(value) == module.IBAN_LENGTHS[country], value
        assert module.iban_country_valid(value), value
        assert module.mod97(value) == 1, value


@pytest.mark.parametrize("country", ["GB", "IE", "FR"])
def test_synth_a_changed_digit_breaks_the_iban_of_every_country(country: str) -> None:
    """Counter control: the check has to refuse what it just accepted, one digit later."""
    module = synth()
    value = module.iban_of(country, 11)
    at = next(index for index, char in enumerate(value) if char.isdigit() and index > 3)
    broken = value[:at] + str((int(value[at]) + 1) % 10) + value[at + 1 :]
    assert broken != value
    assert not module.iban_country_valid(broken), broken


def test_synth_the_broken_iban_of_a_language_keeps_its_country_and_breaks_its_check() -> None:
    """The trap is an IBAN in the right shape whose check digit does not go up."""
    module = synth()
    assert module.IBAN_COUNTRIES["en"] == ("GB", "IE")
    for language, countries in module.IBAN_COUNTRIES.items():
        for seed in range(12):
            value = module.broken_iban(seed, language)
            country = value[:2]
            assert country in countries, (language, value)
            assert len(value) == module.IBAN_LENGTHS[country], (language, value)
            assert not module.iban_country_valid(value), (language, value)


def test_synth_an_english_document_draws_a_british_or_an_irish_account() -> None:
    """The plan asks for GB or IE in English; both have to really come out."""
    module = synth()
    seen = {module.iban_for(seed, "en")[:2] for seed in range(80)}
    assert seen == {"GB", "IE"}, seen
    assert {module.iban_for(seed, "fr")[:2] for seed in range(40)} == {"FR"}
    assert {module.iban_for(seed, "de")[:2] for seed in range(40)} == {"DE"}
    for seed in range(40):
        assert module.iban_country_valid(module.iban_for(seed, "en"))
        assert module.iban_country_valid(module.iban_for(seed, "fr"))


# -- the SIRET of the French authority counterpart -----------------------------------------------


def test_synth_siret_passes_the_luhn_check_of_fourteen_digits() -> None:
    """Luhn over fourteen digits: from the right, every second digit is doubled.

    Computed by hand for the body 1234567890123. Read from the right and
    doubled at the odd distances, the summands are

        3*2=6, 2, 1*2=2, 0, 9*2=18 -> 9, 8, 7*2=14 -> 5, 6, 5*2=10 -> 1, 4,
        3*2=6, 2, 1*2=2

    which add up to 53, so the check digit is (10 - 53 mod 10) mod 10 equals 7
    and the whole number 12345678901237 adds up to 60.
    """
    module = synth()

    assert module.luhn_check(HAND_SIRET_BODY) == HAND_SIRET_CHECK
    assert module.siret_valid(HAND_SIRET_BODY + HAND_SIRET_CHECK)

    total = 0
    for distance, char in enumerate(reversed(HAND_SIRET_BODY + HAND_SIRET_CHECK)):
        value = int(char) * 2 if distance % 2 else int(char)
        total += value - 9 if value > 9 else value
    assert total == 60
    assert total % 10 == 0


def test_synth_siret_refuses_a_number_with_a_changed_digit() -> None:
    module = synth()
    assert not module.siret_valid(HAND_SIRET_BODY + str((int(HAND_SIRET_CHECK) + 1) % 10))
    assert not module.siret_valid("1234567890123")  # thirteen digits are a SIREN, not a SIRET
    for seed in range(30):
        assert module.siret_valid(module.siret(seed))


# -- the identifiers without a published check digit, named as such -------------------------------


@pytest.mark.parametrize(
    ("maker", "checker", "shape"),
    [
        ("utr", "utr_valid", r"\d{10}"),
        ("passport", "passport_valid", r"\d{9}"),
        ("spi", "spi_valid", r"\d{13}"),
        ("cni", "cni_valid", r"\d{12}"),
    ],
)
def test_synth_an_identifier_without_a_check_digit_still_holds_its_shape(maker: str, checker: str, shape: str) -> None:
    """A rule that is only a shape is tested as a shape, never as a check digit."""
    module = synth()
    make = getattr(module, maker)
    valid = getattr(module, checker)
    for seed in range(40):
        value = make(seed)
        assert re.fullmatch(shape, value), (maker, value)
        assert valid(value), (maker, value)
    assert not valid("12")
    assert not valid("x" * len(make(0)))


def test_synth_the_french_tax_number_begins_in_the_range_of_the_rule() -> None:
    """The numero fiscal carries thirteen digits and begins with 0, 1, 2 or 3."""
    module = synth()
    for seed in range(40):
        assert module.spi(seed)[0] in "0123", module.spi(seed)
    assert not module.spi_valid("9" + "1" * 12)


# -- addresses, postcodes and telephone numbers per language ---------------------------------------


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_synth_every_address_of_a_language_holds_the_postcode_shape_of_that_language(language: str) -> None:
    module = synth()
    shape = re.compile(module.POSTCODE_SHAPES[language])
    for seed in range(60):
        where = module.address(seed, frozenset(), language)
        assert shape.fullmatch(where.postcode), (language, where.postcode)
        assert where.street, (language, where)
        assert where.city, (language, where)
        assert where.number.isdigit(), where.number


def test_synth_the_address_of_a_language_is_not_the_address_of_another() -> None:
    """A Musterstrasse in a British letter would be the German document in disguise."""
    module = synth()
    german = {module.address(seed, frozenset(), "de").street for seed in range(40)}
    english = {module.address(seed, frozenset(), "en").street for seed in range(40)}
    french = {module.address(seed, frozenset(), "fr").street for seed in range(40)}
    assert german
    assert english
    assert french
    assert german.isdisjoint(english)
    assert german.isdisjoint(french)
    assert english.isdisjoint(french)
    assert all(street.endswith(("straße", "weg", "platz", "allee", "gasse", "ring")) for street in german)
    assert all(street.split()[-1][0].isupper() for street in english), sorted(english)[:3]
    assert all(street.split()[0].islower() for street in french), sorted(french)[:3]


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_synth_every_phone_number_lies_in_the_documentation_range_of_its_language(language: str) -> None:
    module = synth()
    shape = re.compile(module.PHONE_SHAPES[language])
    for seed in range(60):
        value = module.phone(seed, language)
        assert shape.fullmatch(value), (language, value)


def test_synth_the_block_list_of_a_language_reads_the_streets_of_that_language() -> None:
    """The list is drawn out of the source documents, never out of the building blocks."""
    module = synth()
    english = module.blocklist(["The office at 4 Lavender Hill Road, SW11 5TD London is closed."], "en")
    assert any("lavender" in entry for entry in english), sorted(english)
    french = module.blocklist(["Le bureau se situe 12 rue de la Paix, 75002 Paris."], "fr")
    assert any("rue de la paix" in entry or "paix" in entry for entry in french), sorted(french)
    # The empty set stays empty: a text without an address yields nothing, never a silent green.
    assert module.blocklist(["Nothing of the kind stands in this sentence."], "en") == frozenset()
    assert module.blocklist([], "fr") == frozenset()


@pytest.mark.parametrize("language", ["en", "fr"])
def test_synth_an_address_that_would_hit_the_block_list_of_its_language_is_refused(language: str) -> None:
    module = synth()
    where = module.address(5, frozenset(), language)
    blocked = frozenset({module.fold(where.street)})
    with pytest.raises(module.Refused, match="block list"):
        module.address(5, blocked, language)


@pytest.mark.parametrize("language", ["en", "fr"])
def test_the_block_list_of_the_real_sources_lets_no_invented_address_through(language: str) -> None:
    """The measurement against the real sources of the language, not against a prepared text."""
    module = builder()
    names = [f"{doc['id']}.{doc['format']}" for doc in sources()["documents"] if doc["language"] == language]
    folder = public_corpus()
    texts = [module.source_text(folder / name) for name in names if (folder / name).is_file()]
    if not texts:
        pytest.skip(f"no source of language {language} lies here")
    blocked = synth().blocklist(texts, language)
    checked = 0
    for seed in range(120):
        where = synth().address(seed, blocked, language)
        assert synth().fold(where.street) not in blocked, where.street
        checked += 1
    assert checked == 120


# -- the traps and the offices of every language ----------------------------------------------------


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_synth_every_trap_kind_of_the_plan_stands_in_every_language(language: str) -> None:
    module = synth()
    found = module.traps(11, language)
    assert tuple(trap.kind for trap in found) == module.TRAP_KINDS
    assert {trap.target for trap in found} <= set(metrics().TARGETS[:-1])
    for trap in found:
        assert trap.text.strip(), (language, trap.kind)


def test_synth_the_court_file_number_follows_the_court_system_of_its_language() -> None:
    """A German Aktenzeichen in a British order would be the German document in disguise."""
    module = synth()
    german = {trap.text for seed in range(20) for trap in module.traps(seed, "de") if trap.kind == "court_file_number"}
    english = {trap.text for seed in range(20) for trap in module.traps(seed, "en") if trap.kind == "court_file_number"}
    french = {trap.text for seed in range(20) for trap in module.traps(seed, "fr") if trap.kind == "court_file_number"}
    assert all(text.startswith("Az.") for text in german)
    assert all("EWHC" in text or "EWCA" in text or "UKUT" in text for text in english), sorted(english)[:3]
    assert all("n°" in text for text in french), sorted(french)[:3]


def test_synth_the_french_authority_trap_carries_a_siret_that_goes_up() -> None:
    """The plan asks for a SIRET with a Luhn check for the French authority counterpart."""
    module = synth()
    for seed in range(20):
        text = next(trap.text for trap in module.traps(seed, "fr") if trap.kind == "authority_address")
        found = re.search(r"\b(\d{14})\b", text)
        assert found is not None, text
        assert module.siret_valid(found.group(1)), text


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_synth_the_office_of_the_official_trap_is_a_function_of_that_language(language: str) -> None:
    module = synth()
    offices = module.OFFICES_OF[language]
    assert len(offices) >= 6
    text = next(trap.text for trap in module.traps(3, language) if trap.kind == "official")
    assert any(text.startswith(office) for office in offices), text


# -- the generator: one plan over three languages -------------------------------------------------


def test_the_job_plan_meets_the_target_occupancy_of_every_language() -> None:
    """400 documents, 240 de, 80 en, 80 fr, every cell as sampling.json says."""
    module = builder()
    plan = module.all_jobs()
    assert len(plan) == sampling()["total"]
    assert len({job.doc_id for job in plan}) == len(plan)
    for language in sampling()["languages"]:
        held = [job for job in plan if job.language == language]
        assert len(held) == sampling()["per_language"][language], language
        development = sampling()["development"]["per_language"][language]
        holdout = sampling()["holdout"]["per_language"][language]
        assert sum(1 for job in held if job.part == "development") == development, language
        assert sum(1 for job in held if job.part == "holdout") == holdout, language
        assert len({job.cell for job in held}) == 28 + 4, language
    target = module.target_occupancy()
    assert sum(target.values()) == sampling()["total"]
    assert sorted(set(target.values())) == [2, 6, 18]


def test_every_counted_cell_of_every_language_clears_the_threshold_of_gold_spans() -> None:
    """Finding 1 of 04-08: 2 documents times 15 spans is exactly the threshold and not one more."""
    module = builder()
    floor = sampling()["min_spans_per_document"]
    threshold = sampling()["min_spans_per_cell"]
    per_document: dict[str, int] = {}
    for language in sampling()["languages"]:
        made = one_draft(language)
        per_document[language] = len(made.gold)
        assert per_document[language] >= floor, (language, per_document[language])
    # The German part built 18 spans per document; the margin has to hold here as well.
    assert set(per_document.values()) == {18}, per_document
    for cell, documents in module.target_occupancy().items():
        language = cell.split("/")[1]
        assert documents * per_document[language] >= threshold, (cell, documents)


@pytest.mark.parametrize("language", ["en", "fr"])
def test_every_document_of_a_language_carries_the_same_gold_as_the_german_one(language: str) -> None:
    """The same eighteen places, in the identifiers of the language, so the axes stay comparable.

    The order is deliberately not the same: a British address writes the house
    number before the street and the postcode last, a French one writes the code
    postal before the place. What has to be the same is the multiset of
    categories, so every axis of the report carries the same weight per language.
    """
    module = builder()
    german = one_draft("de")
    other = one_draft(language)
    assert len(other.gold) == len(german.gold)
    assert sorted(mark.category for mark in other.gold) == sorted(mark.category for mark in german.gold)
    assert {mark.category for mark in other.gold} <= set(module.CATEGORIES)
    spans = module.spans_of(other, language)
    assert len(spans) == len(other.gold)
    for span in spans:
        assert span.language == language
        assert other.text[span.start : span.end] == span.text, span.category


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_the_text_tree_of_every_language_carries_gold_where_it_would_otherwise_be_missing(
    language: str,
) -> None:
    """T-04-25 in three languages: header, footnote, table and list of annexes."""
    made = one_draft(language)
    offset = 0
    carried: dict[str, int] = {}
    for block in made.blocks:
        inside = sum(1 for mark in made.gold if offset <= mark.start < offset + len(block.text))
        carried[block.kind] = carried.get(block.kind, 0) + inside
        offset += len(block.text) + 1
    for kind in ("header", "footnote", "attachment", "table", "address"):
        assert carried.get(kind, 0) >= 1, (language, kind, carried)


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_the_positive_control_runs_for_every_language_with_the_same_fuzzy_match(language: str) -> None:
    """Every gold span of the document has to be findable in the document again."""
    module = builder()
    made = one_draft(language)
    assert module.control(made, made.text) == (True, len(made.gold), ())
    without = made.text.replace(made.gold[0].text, "")
    ok, found, missing = module.control(made, without)
    assert not ok
    assert found < len(made.gold)
    assert made.gold[0].category in missing
    assert made.gold[0].text not in " ".join(missing)


@pytest.mark.parametrize("language", ["de", "en", "fr"])
def test_the_vocabulary_gate_of_a_language_knows_only_the_templates_of_that_language(
    language: str,
) -> None:
    """A vocabulary over all three languages would let a German sentence pass in English."""
    module = builder()
    words = module.vocabulary(language)
    assert len(words) > 80, (language, len(words))
    made = one_draft(language)
    assert module.foreign_words(made.text, inserted_of(made), language) == ()
    # Counter control: a sentence of another language is named word by word.
    smuggled = module.foreign_words("Der Vorgang betrifft Sönke Hinrichsen aus Flintbek.", [], language)
    if language == "de":
        assert "Hinrichsen" in smuggled
        assert "Flintbek" in smuggled
    else:
        assert "Vorgang" in smuggled
        assert "betrifft" in smuggled


def test_the_vocabularies_of_two_languages_are_not_the_same_set() -> None:
    module = builder()
    german = module.vocabulary("de")
    english = module.vocabulary("en")
    french = module.vocabulary("fr")
    assert "vorgang" in german
    assert "vorgang" not in english
    assert "annex" in english
    assert "annexe" in french
    assert "hinrichsen" not in german | english | french


# -- the three language gates -------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "fr"])
def test_no_document_of_another_language_carries_a_german_identifier(language: str) -> None:
    """Counter check by pattern search: no German tax id, no Aktenzeichen, no Strasse."""
    module = builder()
    made = one_draft(language)
    assert module.german_findings(made.text, inserted_of(made)) == ()


def test_the_search_for_a_german_identifier_finds_one_when_it_is_there() -> None:
    """Counter control of the gate above: it has to name what it is looking for."""
    module = builder()
    planted = (
        "Die Steuer-Identifikationsnummer 36574261809 steht in der Akte. "
        "Az. 1 BvR 123/24 wurde vergeben. Die Musterstraße 4 ist gemeint."
    )
    found = module.german_findings(planted, [])
    assert any("36574261809" in hit or "tax" in hit.lower() for hit in found), found
    assert any("BvR" in hit or "Az." in hit for hit in found), found
    assert any("straße" in hit.lower() or "strasse" in hit.lower() for hit in found), found
    # And an English sentence of the generator is not named.
    assert module.german_findings("The fee will be refunded to the account of the applicant.", []) == ()


@pytest.mark.parametrize("language", ["de", "fr"])
def test_a_document_of_a_language_with_marks_carries_them_really(language: str) -> None:
    """Real umlauts in German, real accents and cedilla in French, never an ASCII stand in."""
    module = builder()
    made = one_draft(language)
    assert module.mark_findings(made.text, inserted_of(made), language) == ()
    letters = {char for char in made.text if char in module.REAL_LETTERS[language]}
    assert len(letters) >= 3, (language, sorted(letters))


@pytest.mark.parametrize("language", ["de", "fr"])
def test_a_text_whose_marks_were_washed_into_ascii_turns_the_gate_red(language: str) -> None:
    """Counter control: the same text without its marks has to be named."""
    module = builder()
    made = one_draft(language)
    washed = "".join(
        char for char in unicodedata.normalize("NFKD", made.text) if unicodedata.category(char) != "Mn"
    ).replace("ß", "ss")
    assert module.mark_findings(washed, inserted_of(made), language) != ()


def test_the_french_document_carries_a_cedilla_somewhere_in_its_templates() -> None:
    """The plan names the cedilla by itself; a c with a tail is the one mark that is easy to lose."""
    module = builder()
    speech = module.SPEECH["fr"]
    whole = " ".join(
        (
            speech.header,
            speech.address,
            *speech.headings.values(),
            *speech.openings.values(),
            *speech.bodies,
            *speech.fillers,
            speech.table,
            speech.attachment,
            speech.footnote,
            speech.signature,
        )
    )
    assert "ç" in whole or "Ç" in whole, "no cedilla in the French templates"
    assert "é" in whole
    assert "è" in whole or "ê" in whole or "à" in whole


# -- the structure of a source, read in the language of the source ---------------------------------


def test_the_structure_of_a_source_is_read_with_the_words_of_its_language() -> None:
    """Anlage is German; an English annex and a French annexe have to be seen as well."""
    module = builder()
    english = module.structure_of(
        "en-test-01",
        "A first paragraph with enough characters to be counted at all.\n\n"
        "A second paragraph, long enough for the counting as well.\n\nAnnex 1",
        "en",
    )
    assert english.paragraphs == 2
    assert english.has_attachments
    french = module.structure_of(
        "fr-test-01",
        "Un premier paragraphe avec assez de signes pour etre compte.\n\n"
        "Un deuxieme paragraphe, assez long lui aussi pour cela.\n\nAnnexe 1",
        "fr",
    )
    assert french.paragraphs == 2
    assert french.has_attachments
    # Counter control: the German word alone does not make an English structure.
    plain = module.structure_of("en-test-02", "A paragraph without any list of documents at all.", "en")
    assert not plain.has_attachments


def test_a_source_that_carries_no_readable_structure_is_not_counted_as_a_real_one() -> None:
    """Measured on 19.12.2026: five of the six French sources are scans without a text layer.

    The generator writes at least len(bodies) body paragraphs, so a source that
    carries fewer readable blocks than the document it is meant to shape says
    nothing about that shape. Such a source is refused as a real structure and
    the cell falls back to the self written one, which is named in the manifest.
    """
    module = builder()
    stamp = module.structure_of("fr-stamp", "Acte certifie executoire, recu en prefecture le 12 mars.", "fr")
    assert stamp.paragraphs < module.MIN_SOURCE_BLOCKS
    assert not module.usable_structure(stamp)
    body = "\n\n".join([f"Paragraphe numero {at} assez long pour la mesure." for at in range(9)])
    enough = module.structure_of("fr-real", body, "fr")
    assert module.usable_structure(enough)


def test_the_self_written_structure_names_its_language_and_its_doctype() -> None:
    module = builder()
    for language in sampling()["languages"]:
        shape = module.self_written_structure("urteil", language)
        assert shape.origin == "self_written"
        assert shape.source_id == f"self-written-{language}-urteil"


def test_the_measured_source_coverage_matches_what_the_stratification_wrote_down() -> None:
    """Finding 3 of 04-08, counted again here so the statement cannot go stale."""
    present: dict[str, set[str]] = {language: set() for language in sampling()["languages"]}
    for entry in sources()["documents"]:
        present[entry["language"]].add(entry["doctype"])
    written = sampling()["structure_source_coverage"]["doctypes_present"]
    for language, held in present.items():
        assert sorted(held) == sorted(written[language]), language
    assert len(present["en"]) == 3
    assert len(present["fr"]) == 2


@pytest.mark.parametrize("language", ["en", "fr"])
def test_every_structure_of_a_language_is_either_real_and_readable_or_named_self_written(
    language: str,
) -> None:
    """The honest count: how much of the promise of a real structure really rests on one."""
    module = builder()
    held = module.structures(public_corpus(), language)
    assert sorted(held) == sorted(sampling()["doctypes"])
    for doctype, shapes in held.items():
        assert shapes, doctype
        for shape in shapes:
            if shape.origin == "real":
                assert module.usable_structure(shape), (doctype, shape.source_id)
            else:
                assert shape.source_id.startswith(f"self-written-{language}-"), shape.source_id


# -- the OCR language and the cells it can block ----------------------------------------------------


def test_every_language_names_the_ocr_language_of_its_own_documents() -> None:
    module = builder()
    assert module.OCR_LANGUAGES == {"de": "deu", "en": "eng", "fr": "fra"}
    assert module.OCR_LANGUAGES["de"] == module.OCR_LANGUAGE


def test_a_missing_ocr_language_blocks_the_scan_cells_and_names_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A language file that is not there is measured and named, never guessed around.

    The generator never falls back to another language model: a French scan read
    with the English model would measure our stand in and not the language.
    """
    module = builder()
    monkeypatch.setenv(module.TESSDATA_ENV, str(tmp_path))
    # The search also looks in TESSDATA_PREFIX and in the default folder. Both belong to the
    # machine, and a French model lying there would answer in place of the empty folder.
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)
    monkeypatch.setattr(module, "DEFAULT_TESSDATA", str(tmp_path))
    (tmp_path / "eng.traineddata").write_bytes(b"not a real model, only its name")
    assert module.missing_ocr_data("en") == ""
    missing = module.missing_ocr_data("fr")
    assert "fra.traineddata" in missing
    assert str(tmp_path) in missing

    blocked = module.blocked_cells(("en", "fr"))
    assert blocked
    assert all("pdf_scan" in cell for cell in blocked)
    assert all(cell.split("/")[1] == "fr" for cell in blocked)
    assert all("fra.traineddata" in reason for reason in blocked.values())
    # The number of blocked documents is counted, never estimated.
    target = module.target_occupancy(("fr",))
    assert sum(target[cell] for cell in blocked) == 20


def test_no_cell_is_blocked_when_every_language_file_lies_where_it_belongs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Positive control of the gate above: with all three files nothing is blocked."""
    module = builder()
    monkeypatch.setenv(module.TESSDATA_ENV, str(tmp_path))
    for name in ("deu", "eng", "fra"):
        (tmp_path / f"{name}.traineddata").write_bytes(b"not a real model, only its name")
    assert module.blocked_cells(("de", "en", "fr")) == {}


# -- the German path of plan 04-09 is not touched ----------------------------------------------------


def test_the_german_path_reproduces_the_gold_of_plan_04_09_span_by_span() -> None:
    """The regression proof of the plan: by the gold, not by the hash of the file.

    LibreOffice stamps a creation time into every file, so a byte comparison is
    impossible (finding 2 of 04-09). What has to stay the same is the gold: the
    same document identifier, the same places, the same values, the same
    categories and the same name origins out of the same seed.

    The gold is the old form of the development part (old_form_records), and every German
    document of the development part is compared, no fewer: the count is the count of its
    rows in the manifest (plan 04-29; the sealed holdout is not read).
    """
    module = builder()
    records = old_form_records()
    if not records:
        pytest.skip("the gold standard of plan 04-09 lies beside the documents and is not here")
    wanted: dict[str, list[dict[str, Any]]] = {}
    for held in records:
        if held["type"] == "gold" and held["language"] == "de":
            wanted.setdefault(held["doc_id"], []).append(held)
    if not wanted:
        pytest.skip("the gold standard beside the documents carries no German span")

    # Vier Dokumente des Laufs von 04-09 tragen attempts 2: ihr erster Versuch wurde
    # verworfen und ein neues Dokument gezogen (salt 1). Der Vergleich muss denselben
    # Versuch nachbauen, sonst vergliche er zwei verschiedene Dokumente.
    salts = {row["doc_id"]: int(row["attempts"]) - 1 for row in manifest()["files"] if row["language"] == "de"}
    plan = module.structures(public_corpus(), "de")
    checked = 0
    for job in module.jobs("de"):
        if job.doc_id not in wanted:
            continue
        shapes = plan[job.doctype]
        shape = shapes[(job.ordinal - 1) % len(shapes)]
        salt = salts.get(job.doc_id, 0)
        made = module.draft(job.doc_id, job.doctype, job.fmt, job.part, shape, frozenset(), salt, "de")
        found = [
            {"start": mark.start, "end": mark.end, "text": mark.text, "category": mark.category, "origin": mark.origin}
            for mark in made.gold
        ]
        expected = [
            {key: line[key] for key in ("start", "end", "text", "category", "origin")} for line in wanted[job.doc_id]
        ]
        assert found == expected, job.doc_id
        checked += 1
    german = [row for row in manifest()["files"] if row["language"] == "de" and row["part"] == "development"]
    assert checked == len(german), (checked, len(german))


# -- the manifest over three languages ----------------------------------------------------------------


def test_the_manifest_names_every_language_and_counts_its_documents() -> None:
    held = manifest()
    assert held["languages"] == list(sampling()["languages"])
    counted: dict[str, int] = {}
    for row in held["files"]:
        counted[row["language"]] = counted.get(row["language"], 0) + 1
    assert counted == held["per_language"]
    assert sum(counted.values()) == held["documents"] == len(held["files"])
    assert counted["de"] == sampling()["per_language"]["de"]


def test_the_manifest_holds_the_target_occupancy_of_every_cell_or_names_why_it_does_not() -> None:
    """A cell under its target is either filled or blocked with a reason; never silently short."""
    module = builder()
    held = manifest()
    blocked = held["blocked_cells"]
    is_now: dict[str, int] = {}
    for row in held["files"]:
        is_now[module.cell_of(row["part"], row["language"], row["format"], row["doctype"])] = (
            is_now.get(module.cell_of(row["part"], row["language"], row["format"], row["doctype"]), 0) + 1
        )
    short: list[str] = []
    for cell, target in module.target_occupancy().items():
        if is_now.get(cell, 0) == target:
            continue
        if cell in blocked and is_now.get(cell, 0) == 0 and blocked[cell].strip():
            continue
        short.append(f"{cell}: ist {is_now.get(cell, 0)}, soll {target}")
    assert short == []


def test_a_blocked_cell_without_a_reason_turns_the_rule_red() -> None:
    """Counter control: the exception above only holds for a cell that says why."""
    module = builder()
    target = module.target_occupancy()
    cell = next(iter(target))
    assert module.cell_is_excused(cell, 0, target[cell], {cell: "a named reason"})
    assert not module.cell_is_excused(cell, 0, target[cell], {cell: "   "})
    assert not module.cell_is_excused(cell, 0, target[cell], {})
    assert not module.cell_is_excused(cell, 1, target[cell], {cell: "a named reason"})
    assert module.cell_is_excused(cell, target[cell], target[cell], {})


@pytest.mark.parametrize("language", ["en", "fr"])
def test_every_document_of_a_language_in_the_manifest_holds_the_floor_of_gold_spans(language: str) -> None:
    floor = sampling()["min_spans_per_document"]
    held = [row for row in manifest()["files"] if row["language"] == language]
    assert held, language
    assert [row["doc_id"] for row in held if row["gold_spans"] < floor] == []


def test_every_counted_cell_of_the_manifest_is_named_against_the_threshold() -> None:
    """Threat T-04-34: a cell under 30 gold spans is named, never left out."""
    module = builder()
    threshold = sampling()["min_spans_per_cell"]
    spans: dict[str, int] = {}
    for row in manifest()["files"]:
        cell = module.cell_of(row["part"], row["language"], row["format"], row["doctype"])
        spans[cell] = spans.get(cell, 0) + row["gold_spans"]
    blocked = manifest()["blocked_cells"]
    thin = {cell: held for cell, held in spans.items() if held < threshold}
    assert thin == {}, thin
    # Every cell of the stratification appears either with its spans or as blocked.
    for cell in module.target_occupancy():
        assert cell in spans or cell in blocked, cell


def test_the_manifest_counts_the_real_and_the_self_written_structure_per_language() -> None:
    """How much of the promise of a real structure rests on a self written one, per language."""
    counted: dict[str, dict[str, int]] = {}
    for row in manifest()["files"]:
        held = counted.setdefault(row["language"], {})
        held[row["structure_source"]] = held.get(row["structure_source"], 0) + 1
    assert counted == manifest()["structure_source_counts"]
    for language, held in counted.items():
        assert set(held) <= {"real", "self_written"}, language
        assert sum(held.values()) == manifest()["per_language"][language], language


@pytest.mark.parametrize("language", ["en", "fr"])
def test_every_name_origin_of_a_language_is_counted_against_its_minimum(language: str) -> None:
    """The minimum of sampling.json is per group AND language, so it is counted per language."""
    wanted = sampling()["min_spans_per_cell"]
    found: dict[str, int] = {}
    for row in manifest()["files"]:
        if row["language"] != language:
            continue
        for origin, count in row["origin_counts"].items():
            found[origin] = found.get(origin, 0) + count
    assert sorted(found) == sorted(metrics().ORIGINS), language
    thin = {origin: count for origin, count in found.items() if count < wanted}
    assert thin == {}, (language, thin)


def test_the_gold_standard_carries_the_language_of_every_span() -> None:
    records = gold_records()
    if not records:
        pytest.skip("the gold standard lies beside the documents and is not here")
    languages: dict[str, int] = {}
    for held in records:
        if held["type"] != "gold":
            continue
        assert held["language"] in sampling()["languages"], held["doc_id"]
        languages[held["language"]] = languages.get(held["language"], 0) + 1
    assert sorted(languages) == sorted(sampling()["languages"])
    # The development part alone (plan 04-29): the gold of the sealed holdout is not read.
    rows = [row for row in manifest()["files"] if row["part"] == "development"]
    wanted = {row["language"]: 0 for row in rows}
    for row in rows:
        wanted[row["language"]] += row["gold_spans"]
    assert languages == wanted


def test_no_document_of_the_three_languages_lies_in_the_tree() -> None:
    """T-04-24 again, now over the names of all three languages."""
    names = {row["name"] for row in manifest()["files"]}
    assert len(names) == len(manifest()["files"])
    skipped = {".git", "node_modules", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
    walked = [
        path for path in REPO_ROOT.rglob("*") if path.is_file() and not any(part in skipped for part in path.parts)
    ]
    assert any(path.name == "build_testset.py" for path in walked)
    assert [path.name for path in walked if path.name in names] == []


def _counts_ok(value: Any, allowed: Sequence[str]) -> bool:
    if not isinstance(value, dict):
        return False
    return all(key in allowed and isinstance(count, int) and count > 0 for key, count in value.items())


def test_no_manifest_line_of_a_new_language_carries_a_gold_text() -> None:
    """The closed shape of a line, checked again for the languages of this plan."""
    module = builder()
    allowed_categories = set(module.CATEGORIES)
    for row in manifest()["files"]:
        if row["language"] == "de":
            continue
        assert _counts_ok(row["gold_counts"], sorted(allowed_categories)), row["doc_id"]
        assert _counts_ok(row["origin_counts"], metrics().ORIGINS), row["doc_id"]
        assert row["personal_data"] in ("none", "officials_only"), row["doc_id"]
        for key, value in row.items():
            if isinstance(value, str):
                assert "\n" not in value, (row["doc_id"], key)


def test_the_manifest_tells_which_languages_this_run_built_and_which_it_carried() -> None:
    """A carried line still describes a file on disk; the hash test holds it against the folder."""
    held = manifest()
    built = set(held["built_languages"])
    carried = set(held["carried_languages"])
    assert built | carried == set(sampling()["languages"])
    assert built & carried == set()
    assert built


def test_the_row_of_a_carried_language_is_not_silently_invented(tmp_path: Path) -> None:
    """Counter control of the carry over: a row of a language that was built is never carried."""
    module = builder()
    existing = {"files": [{"doc_id": "de-dev-odt-urteil-01", "language": "de"}]}
    path = tmp_path / "old.json"
    path.write_text(json.dumps(existing), encoding="utf-8")
    assert module.carried_rows(path, ("en", "fr")) == existing["files"]
    assert module.carried_rows(path, ("de", "en", "fr")) == []
    assert module.carried_rows(tmp_path / "nothing.json", ("en",)) == []


def test_the_manifest_about_text_names_no_language_as_the_only_one() -> None:
    """The header of the manifest of 04-09 said de; a three language manifest may not."""
    held = manifest()
    assert "language" not in held
    assert isinstance(held["about"], str)
    assert "Gold" in held["about"] or "gold" in held["about"]


def test_the_measured_numbers_of_this_plan_stand_in_the_manifest_and_nowhere_else() -> None:
    """No gold value, no person, no address: only numbers, flags and words of closed lists."""
    text = MANIFEST.read_text(encoding="utf-8")
    held = manifest()
    for row in held["files"]:
        assert row["doc_id"] in text
    # A manifest that carried a gold value would carry a word out of no closed list; the
    # closed shape per line is held in test_build_testset.py over every line of every language.
    assert "gold_text" not in text
    assert "@" not in text.replace("outdir_env", "")


def _language_of(cell: str) -> str:
    return cell.split("/")[1]


def test_the_cell_key_carries_the_language_so_two_languages_never_share_a_cell() -> None:
    module = builder()
    cells = module.target_occupancy()
    assert len(cells) == 3 * (28 + 4)
    assert {_language_of(cell) for cell in cells} == set(sampling()["languages"])
    assert module.cell_of("development", "en", "odt", "urteil") == "development/en/odt/urteil"
    # The holdout is counted without the doctype (04-08), in every language.
    assert module.cell_of("holdout", "fr", "odt", "urteil") == "holdout/fr/odt"


def test_the_generator_still_refuses_a_target_inside_the_repository() -> None:
    module = builder()
    with pytest.raises(module.Refused, match="Baum"):
        module.outside_repository(REPO_ROOT / "ci" / "corpus")


def test_the_builder_imports_no_product_module() -> None:
    """The generator of a test set never imports the thing it is built to measure."""
    text = BUILDER.read_text(encoding="utf-8")
    assert "from src" not in text
    assert "import src" not in text
    assert "pii_redaction" not in text


def test_the_language_tables_cover_exactly_the_languages_of_the_stratification() -> None:
    module = builder()
    assert sorted(module.SPEECH) == sorted(sampling()["languages"])
    assert sorted(module.LANGUAGES) == sorted(sampling()["languages"])
    for language, speech in module.SPEECH.items():
        assert speech.language == language
        assert sorted(speech.headings) == sorted(sampling()["doctypes"]), language
        assert sorted(speech.openings) == sorted(sampling()["doctypes"]), language
        assert len(speech.bodies) == 5, language
        assert len(speech.fillers) == 5, language


def test_every_template_of_every_language_fills_without_a_leftover_slot() -> None:
    """A slot that no language fills would stand in the document as a brace."""
    module = builder()
    for language in module.LANGUAGES:
        made = one_draft(language)
        assert "{" not in made.text, language
        assert "}" not in made.text, language


def test_the_header_of_a_document_names_its_language_in_its_identifier() -> None:
    module = builder()
    for language in module.LANGUAGES:
        job = module.jobs(language)[0]
        assert job.doc_id.startswith(f"{language}-"), job.doc_id
        assert job.language == language


def test_the_three_languages_draw_different_people_out_of_the_same_table() -> None:
    """The same eight origin groups in every language; a Turkish name in a British letter."""
    module = builder()
    people: dict[str, set[str]] = {}
    origins: dict[str, set[str]] = {}
    for language in module.LANGUAGES:
        for job in module.jobs(language)[:20]:
            shape = module.self_written_structure(job.doctype, language)
            made = module.draft(job.doc_id, job.doctype, job.fmt, job.part, shape, frozenset(), 0, language)
            for mark in made.gold:
                if mark.category == "PERSON":
                    people.setdefault(language, set()).add(mark.text)
                    origins.setdefault(language, set()).add(mark.origin)
    assert sorted(people) == sorted(module.LANGUAGES)
    for language in module.LANGUAGES:
        assert len(origins[language]) >= 3, (language, origins[language])
        assert origins[language] <= set(metrics().ORIGINS)
    assert len(people["en"] & people["de"]) < len(people["en"])


def test_the_salutation_of_a_person_follows_the_language_of_the_document() -> None:
    module = synth()
    assert module.person(3, "de", "de").salutation in ("Herr", "Frau")
    assert module.person(3, "de", "en").salutation in ("Mr", "Ms")
    assert module.person(3, "de", "fr").salutation in ("Monsieur", "Madame")


def test_the_manifest_of_this_plan_carries_the_languages_of_the_decision() -> None:
    """D-04-04 of the owner: all three languages are filled, not only prepared."""
    held = manifest()
    assert held["per_language"]["en"] == sampling()["per_language"]["en"]
    filled = {language for language, count in held["per_language"].items() if count > 0}
    assert filled == set(sampling()["languages"])


def _blocked_documents(held: Mapping[str, Any], module: ModuleType) -> int:
    target = module.target_occupancy()
    return sum(target[cell] for cell in held["blocked_cells"] if cell in target)


def test_the_manifest_adds_up_to_four_hundred_documents_or_names_the_difference() -> None:
    """400 is the target of the stratification; a shortfall is named cell by cell."""
    module = builder()
    held = manifest()
    assert held["documents"] + _blocked_documents(held, module) == sampling()["total"]
