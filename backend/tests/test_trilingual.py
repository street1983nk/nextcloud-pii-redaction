"""Owner rule: everything user facing exists in German, English and French.

German comes first (README.md is German). The rule covers, and this module holds:

- the READMEs: README.md (de), README.en.md, README.fr.md
- every user document under docs/: <name>.md (de) with <name>.en.md and
  <name>.fr.md beside it, in both directions
- the store texts: name, summary and description of backend/appinfo/info.xml in the
  English default, lang="de" and lang="fr"
- the l10n catalogues: backend/l10n/de.json, en.json, fr.json with exactly the
  same keys and no empty value (empty since the settings page was removed)
- the PHP app catalogues php/l10n/{de,de_DE,en,fr}.json (section at the end)

Each rule has a mutated sample that has to make it fire, so a gate whose body
was deleted cannot stay green.
"""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from xml.etree import ElementTree

from tests.conftest import BACKEND_ROOT, REPO_ROOT

LANGUAGES = ("de", "en", "fr")
README_FILES = {"de": "README.md", "en": "README.en.md", "fr": "README.fr.md"}
DOCS = REPO_ROOT / "docs"
L10N = BACKEND_ROOT / "l10n"
INFO_XML = BACKEND_ROOT / "appinfo" / "info.xml"
STORE_ELEMENTS = ("name", "summary", "description")


def missing_doc_languages(names: list[str]) -> list[str]:
    """The language editions missing from a list of markdown file names."""
    bases = set()
    for name in names:
        stem = name.removesuffix(".md")
        bases.add(stem.removesuffix(".en").removesuffix(".fr"))
    missing = []
    for base in sorted(bases):
        for name in (f"{base}.md", f"{base}.en.md", f"{base}.fr.md"):
            if name not in names:
                missing.append(name)
    return missing


def store_languages_missing(source: str) -> list[str]:
    """Every store element whose de, en (default) or fr edition is missing or empty."""
    info = ElementTree.fromstring(source)  # noqa: S314 - our own file
    findings = []
    for kind in STORE_ELEMENTS:
        present = {element.get("lang", "en"): (element.text or "").strip() for element in info.findall(kind)}
        findings += [f"{kind} lang={language}" for language in LANGUAGES if not present.get(language)]
    return findings


def catalogue_findings(catalogues: dict[str, dict[str, str]]) -> list[str]:
    """Missing languages, keys that exist in one catalogue only, and empty values."""
    findings = [f"l10n/{language}.json is missing" for language in LANGUAGES if language not in catalogues]
    every_key = set().union(*(set(table) for table in catalogues.values())) if catalogues else set()
    for language, table in sorted(catalogues.items()):
        findings += [f"l10n/{language}.json lacks {key!r}" for key in sorted(every_key - set(table))]
        findings += [
            f"l10n/{language}.json has an empty value for {key!r}" for key, value in table.items() if not value
        ]
    return findings


def load_catalogues() -> dict[str, dict[str, str]]:
    """Every l10n/<lang>.json as language -> translations."""
    return {
        path.stem: json.loads(path.read_text(encoding="utf-8"))["translations"] for path in sorted(L10N.glob("*.json"))
    }


# -- the real tree -------------------------------------------------------------


def test_the_three_readmes_exist_and_link_each_other() -> None:
    for language, name in README_FILES.items():
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        others = [other for key, other in README_FILES.items() if key != language]
        assert all(f"({other})" in text for other in others), name


def test_every_user_document_exists_in_three_languages() -> None:
    names = sorted(path.name for path in DOCS.glob("*.md"))

    assert names, "docs/ carries no user document, so this gate would judge nothing"
    assert missing_doc_languages(names) == []


def test_the_store_texts_exist_in_three_languages() -> None:
    assert store_languages_missing(INFO_XML.read_text(encoding="utf-8")) == []


def test_the_catalogues_carry_the_same_keys_in_three_languages() -> None:
    assert catalogue_findings(load_catalogues()) == []


# -- self tests: every rule has to be able to fire ------------------------------


def test_a_missing_document_edition_is_reported_in_both_directions() -> None:
    assert missing_doc_languages(["a.md", "a.en.md", "a.fr.md"]) == []
    assert missing_doc_languages(["a.md", "a.en.md"]) == ["a.fr.md"]
    assert missing_doc_languages(["b.en.md", "b.fr.md"]) == ["b.md"]


def test_a_missing_store_language_is_reported() -> None:
    sample = (
        "<info><name>N</name><name lang='de'>N</name><name lang='fr'>N</name>"
        "<summary>S</summary><summary lang='de'>S</summary>"
        "<description>D</description><description lang='de'>D</description><description lang='fr'> </description>"
        "</info>"
    )

    assert store_languages_missing(sample) == ["summary lang=fr", "description lang=fr"]


def test_a_key_in_one_catalogue_only_is_reported() -> None:
    catalogues = {"de": {"A": "A-de", "B": "B-de"}, "en": {"A": "A"}, "fr": {"A": ""}}

    assert catalogue_findings(catalogues) == [
        "l10n/en.json lacks 'B'",
        "l10n/fr.json lacks 'B'",
        "l10n/fr.json has an empty value for 'A'",
    ]
    assert catalogue_findings({"de": {}, "en": {}}) == ["l10n/fr.json is missing"]


# -- the PHP app catalogues (plan 01-03) -------------------------------------------
#
# php/l10n carries de, de_DE, en and fr. de and de_DE hold the same impersonal
# text (UI-SPEC: correct in both registers). Rules on top of the key parity:
# placeholders survive translation, French has U+00A0 before : ; ? ! and inside
# guillemets, every value has at most three sentences and 240 characters (the
# hard limit; the guide value of two sentences is the owner's review in plan
# 20), admin banners carry no version placeholder, and every text the PHP app
# sends through t() or n() is a key of every catalogue.

PHP_ROOT = REPO_ROOT / "php"
PHP_L10N = PHP_ROOT / "l10n"
PHP_LANGUAGES = ("de", "de_DE", "en", "fr")
NBSP = chr(0x00A0)
NB_HYPHEN = chr(0x2011)
NARROW_NBSP = chr(0x202F)
ELLIPSIS = chr(0x2026)
GUILLEMET_OPEN = chr(0x00AB)
GUILLEMET_CLOSE = chr(0x00BB)
MAX_SENTENCES = 3
MAX_CHARACTERS = 240
PLACEHOLDER = re.compile(r"%(?:\d+\$)?[sd]|%n")
URL = re.compile(r"https?://\S+")
SENTENCE_END = re.compile("[.?!" + ELLIPSIS + r"](?=\s|$)")
# The admin banners of the eight backend states plus the failed recheck.
ADMIN_BANNER_KEYS = (
    "Both apps are connected.",
    "Minor version difference. Analyses run; align both apps at the next update.",
    "The versions do not match. No analysis starts until both are the same.",
    "The backend is not installed. Without it, no analysis starts.",
    "The backend is disabled. No analysis starts until it is enabled again.",
    "The backend does not respond. Check that it is running and that the deploy daemon can be reached.",
    (
        "The backend cannot connect to this app. No analysis starts. "
        "The Nextcloud log and the backend log show the reason."
    ),
    "AppAPI is not enabled. The backend only runs through AppAPI.",
    "The state could not be checked again. Shown is the state from when the page was loaded.",
)
_Q = r"""(['"])(.*?)(?<!\\)"""
_TS_T = re.compile(r"\bt\(\s*'pii_redaction'\s*,\s*" + _Q + r"\1", re.DOTALL)
_TS_N = re.compile(r"\bn\(\s*'pii_redaction'\s*,\s*" + _Q + r"\1\s*,\s*" + r"""(['"])(.*?)(?<!\\)\3""", re.DOTALL)
_PHP_T = re.compile(r"\$(?:this->)?l(?:10n)?->t\(\s*" + _Q + r"\1", re.DOTALL)
_PHP_N = re.compile(r"\$(?:this->)?l(?:10n)?->n\(\s*" + _Q + r"\1\s*,\s*" + r"""(['"])(.*?)(?<!\\)\3""", re.DOTALL)

type Value = str | list[str]


def load_php_catalogues() -> dict[str, dict[str, Value]]:
    return {
        language: json.loads((PHP_L10N / f"{language}.json").read_text(encoding="utf-8"))["translations"]
        for language in PHP_LANGUAGES
        if (PHP_L10N / f"{language}.json").is_file()
    }


def forms(value: Value) -> list[str]:
    return value if isinstance(value, list) else [value]


def placeholder_findings(catalogues: dict[str, dict[str, Value]], reference: str = "en") -> list[str]:
    """Placeholders of the reference value that a translation dropped or added."""
    findings = []
    for key, value in catalogues.get(reference, {}).items():
        wanted = sorted(set(PLACEHOLDER.findall(" ".join(forms(value)))))
        for language, table in sorted(catalogues.items()):
            for text in forms(table.get(key, "")):
                found = sorted(set(PLACEHOLDER.findall(text)))
                if found != wanted:
                    findings.append(f"{language}: {key!r} has {found}, expected {wanted}")
    return findings


def french_spacing_findings(text: str) -> list[str]:
    """French typography: U+00A0 before : ; ? ! and inside guillemets."""
    stripped = URL.sub("", PLACEHOLDER.sub("X", text))
    spaces = (NBSP, NARROW_NBSP)
    findings = []
    for match in re.finditer(r"[:;?!]", stripped):
        if stripped[match.start() - 1 : match.start()] not in spaces:
            findings.append(f"{match.group(0)!r} without U+00A0 in {text!r}")
    for match in re.finditer(GUILLEMET_OPEN, stripped):
        if stripped[match.end() : match.end() + 1] not in spaces:
            findings.append(f"opening guillemet without U+00A0 in {text!r}")
    for match in re.finditer(GUILLEMET_CLOSE, stripped):
        if stripped[match.start() - 1 : match.start()] not in spaces:
            findings.append(f"closing guillemet without U+00A0 in {text!r}")
    return findings


def brevity_findings(text: str) -> list[str]:
    """The hard limit of the brevity rule: three sentences, 240 characters."""
    findings = []
    sentences = len(SENTENCE_END.findall(PLACEHOLDER.sub("X", text)))
    if sentences > MAX_SENTENCES:
        findings.append(f"{sentences} sentences in {text[:60]!r}")
    if len(text) > MAX_CHARACTERS:
        findings.append(f"{len(text)} characters in {text[:60]!r}")
    return findings


def used_texts(source: str, *, php: bool) -> set[str]:
    """Keys a source sends through t() or n() of the PHP app."""
    single, plural = (_PHP_T, _PHP_N) if php else (_TS_T, _TS_N)
    keys = {match.group(2) for match in single.finditer(source)}
    keys |= {f"_{match.group(2)}_::_{match.group(4)}_" for match in plural.finditer(source)}
    return keys


def _ui_sources() -> list[tuple[Path, bool]]:
    found: list[tuple[Path, bool]] = []
    for pattern in ("src/**/*.ts", "src/**/*.vue"):
        found += [(path, False) for path in sorted(PHP_ROOT.glob(pattern))]
    for pattern in ("lib/**/*.php", "templates/*.php"):
        found += [(path, True) for path in sorted(PHP_ROOT.glob(pattern))]
    return found


def test_the_php_catalogues_carry_the_same_keys_in_four_language_codes() -> None:
    catalogues = load_php_catalogues()
    assert set(catalogues) == set(PHP_LANGUAGES)
    reference = set(catalogues["en"])
    assert all(set(table) == reference for table in catalogues.values())
    assert len(reference) >= 60
    empty = [key for table in catalogues.values() for key, value in table.items() if not all(forms(value))]
    assert empty == []


def test_de_and_de_DE_are_the_same_text() -> None:
    catalogues = load_php_catalogues()
    assert catalogues["de"] == catalogues["de_DE"]


def test_the_plural_forms_fit_the_languages() -> None:
    for language in PHP_LANGUAGES:
        plural = json.loads((PHP_L10N / f"{language}.json").read_text(encoding="utf-8"))["pluralForm"]
        assert plural == ("nplurals=2; plural=(n > 1);" if language == "fr" else "nplurals=2; plural=(n != 1);")


def test_every_placeholder_survives_translation() -> None:
    assert placeholder_findings(load_php_catalogues()) == []
    backend: dict[str, dict[str, Value]] = {language: dict(table) for language, table in load_catalogues().items()}
    assert placeholder_findings(backend) == []


def test_french_values_carry_the_narrow_spacing() -> None:
    values = [text for value in load_php_catalogues()["fr"].values() for text in forms(value)]
    values += list(load_catalogues()["fr"].values())
    assert any(NBSP in text for text in values), "positive control: no U+00A0 at all in French"
    assert [finding for text in values for finding in french_spacing_findings(text)] == []


def test_every_value_stays_within_three_sentences_and_240_characters() -> None:
    values = [text for table in load_php_catalogues().values() for value in table.values() for text in forms(value)]
    values += [text for table in load_catalogues().values() for text in table.values()]
    assert [finding for text in values for finding in brevity_findings(text)] == []


def test_no_admin_banner_names_a_version() -> None:
    for language, table in load_php_catalogues().items():
        for key in ADMIN_BANNER_KEYS:
            assert key in table, f"{language} lacks the banner {key!r}"
            assert not PLACEHOLDER.search(" ".join(forms(table[key]))), f"{language}: {key!r} has a placeholder"


def test_every_text_the_php_app_uses_is_in_every_catalogue() -> None:
    catalogues = load_php_catalogues()
    missing = []
    for path, php in _ui_sources():
        for key in used_texts(path.read_text(encoding="utf-8"), php=php):
            missing += [f"{path.name}: {key!r} not in {lang}" for lang, table in catalogues.items() if key not in table]
    assert missing == []


def test_self_placeholders_fire_on_a_dropped_one() -> None:
    good: dict[str, dict[str, Value]] = {"en": {"Review: %s": "Review: %s"}, "de": {"Review: %s": "Prüfung: %s"}}
    assert placeholder_findings(good) == []
    dropped: dict[str, dict[str, Value]] = {**good, "fr": {"Review: %s": "Vérification"}}
    assert placeholder_findings(dropped) == ["fr: 'Review: %s' has [], expected ['%s']"]
    plural: dict[str, dict[str, Value]] = {
        "en": {"_%n job_::_%n jobs_": ["%n job", "%n jobs"]},
        "de": {"_%n job_::_%n jobs_": ["%d Auftrag", "%n Aufträge"]},
    }
    assert placeholder_findings(plural) == ["de: '_%n job_::_%n jobs_' has ['%d'], expected ['%n']"]


def test_self_french_spacing_fires_on_a_plain_space_and_a_missing_one() -> None:
    assert french_spacing_findings("Vérification" + NBSP + ": %s") == []
    assert french_spacing_findings("Vérification : %s") != []
    assert french_spacing_findings("Vraiment?") != []
    assert french_spacing_findings(GUILLEMET_OPEN + "PII Redaction" + GUILLEMET_CLOSE) != []
    assert french_spacing_findings(GUILLEMET_OPEN + NBSP + "PII" + NBSP + GUILLEMET_CLOSE) == []
    assert french_spacing_findings("Voir https://example.org/a?b=c") == []
    assert french_spacing_findings("%1$s sur %2$s pages") == []


def test_self_brevity_fires_on_four_sentences_and_241_characters() -> None:
    four_sentences = "Eins. Zwei. Drei. Vier."
    assert brevity_findings(four_sentences) == [f"4 sentences in {four_sentences!r}"]
    assert brevity_findings("a" * 241) == ["241 characters in " + repr("a" * 60)]
    three_at_limit = "Eins. Zwei. " + "x" * 227 + "."
    assert len(three_at_limit) == MAX_CHARACTERS
    assert brevity_findings(three_at_limit) == []
    assert brevity_findings("Wird angelegt" + ELLIPSIS) == []


def test_self_the_text_extraction_finds_t_and_n_calls() -> None:
    ts = "t('pii_redaction', 'Open review page') + n('pii_redaction', '%n job is ahead.', '%n jobs are ahead.', k)"
    assert used_texts(ts, php=False) == {"Open review page", "_%n job is ahead._::_%n jobs are ahead._"}
    php = "$this->l->t('A review is ready'); $l->t(\"Review: %s\", [$n]);"
    assert used_texts(php, php=True) == {"A review is ready", "Review: %s"}
    assert used_texts("t('other_app', 'Foreign')", php=False) == set()


# -- quick 261128-st4: the card of render_timeout -------------------------------------------

#
# Owner acceptance 29.11.2026 (quick 261129-daj): new second line, German byte exact as
# approved. The French line broke at the hyphen of "celui-ci" at 375 px, so the new French
# text joins both pronoun hyphens with U+2011 NON-BREAKING HYPHEN.

RENDER_TIMEOUT_TITLE = "The document is too complex to convert"
RENDER_TIMEOUT_REMEDY = "Save it as PDF, upload it and check again."
OLD_RENDER_TIMEOUT_REMEDY = "Upload it as PDF and analyse that."
RENDER_TIMEOUT_FR_REMEDY = "Enregistrez" + NB_HYPHEN + "le en PDF, téléversez" + NB_HYPHEN + "le et relancez l'analyse."
RENDER_TIMEOUT_TEXTS = {
    "de": ("Das Dokument ist zu aufwendig für die Umwandlung", "Als PDF speichern, hochladen und erneut prüfen."),
    "de_DE": ("Das Dokument ist zu aufwendig für die Umwandlung", "Als PDF speichern, hochladen und erneut prüfen."),
    "en": (RENDER_TIMEOUT_TITLE, RENDER_TIMEOUT_REMEDY),
    "fr": ("Le document est trop complexe pour la conversion", RENDER_TIMEOUT_FR_REMEDY),
}
TOO_LARGE_REMEDY = "It exceeds a safety limit. Split it into smaller files or reduce the images."
# An ASCII hyphen-minus between a letter and a French clitic pronoun is a line break
# opportunity in every browser; U+2011 is not. Quick 261129-do6 added the inversion
# clitics (il, elle, ils, elles, on, je, tu) and the euphonic t of "a-t-il"; longer
# alternatives come first so findall reports the whole word.
FRENCH_CLITICS = (
    "leur",
    "les",
    "lui",
    "le",
    "la",
    "moi",
    "toi",
    "nous",
    "vous",
    "en",
    "y",
    "ci",
    "là",
    "elles",
    "elle",
    "ils",
    "il",
    "on",
    "je",
    "tu",
    "t",
)
_BREAKABLE_HYPHEN = re.compile(r"[^\W\d_]+-(?:" + "|".join(FRENCH_CLITICS) + r")\b")
# Every word of the French catalogue that keeps a plain ASCII hyphen on purpose, with
# the reason. Owner 29.11.2026 (quick 261129-do6).
FRENCH_PLAIN_HYPHENS: dict[str, str] = {
    # Lexical compound adverb, not verb plus pronoun: a break after its hyphen
    # ("peut-" / "être") reads as one word split at its joint.
    "peut-être": "compound adverb, a break after the hyphen reads normally",
    # Compound noun (hint word unused_header_footer, 03-TEXTS.md Gruppe 3, released
    # 2026-12-16): the hyphen is a word joint, not verb plus pronoun, so U+2011
    # does not apply.
    "En-tête": "compound noun, the hyphen is a word joint",
}
_PLAIN_HYPHEN_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)+")


def breakable_hyphen_findings(text: str, allowed: Mapping[str, str] = FRENCH_PLAIN_HYPHENS) -> list[str]:
    """Every word that joins a letter and a French clitic with a plain, breakable hyphen."""
    return [word for word in _BREAKABLE_HYPHEN.findall(text) if word not in allowed]


def plain_hyphen_words(text: str) -> list[str]:
    """Every word of letters that an ASCII hyphen-minus joins (digits do not count)."""
    return _PLAIN_HYPHEN_WORD.findall(text)


def _js_catalogue(language: str, directory: Path = PHP_L10N) -> dict[str, Value]:
    text = (directory / f"{language}.js").read_text(encoding="utf-8")
    body = text[text.index("{") : text.rindex("}") + 1]
    return json.loads(body)


def test_the_render_timeout_card_is_in_every_language() -> None:
    vue = (PHP_ROOT / "src" / "ReviewPlaceholder.vue").read_text(encoding="utf-8")
    assert "case 'render_timeout':" in vue
    case = vue[vue.index("case 'render_timeout':") :]
    case = case[: case.index("case '", len("case 'render_timeout':"))]
    assert f"'{RENDER_TIMEOUT_TITLE}'" in case
    assert f"'{RENDER_TIMEOUT_REMEDY}'" in case
    assert OLD_RENDER_TIMEOUT_REMEDY not in vue
    catalogues = load_php_catalogues()
    for language, (title, remedy) in RENDER_TIMEOUT_TEXTS.items():
        for source, catalogue in (
            (f"{language}.json", catalogues[language]),
            (f"{language}.js", _js_catalogue(language)),
        ):
            assert catalogue.get(RENDER_TIMEOUT_TITLE) == title, source
            assert catalogue.get(RENDER_TIMEOUT_REMEDY) == remedy, source
            assert OLD_RENDER_TIMEOUT_REMEDY not in catalogue, source
    assert "für" in RENDER_TIMEOUT_TEXTS["de"][0]
    assert "prüfen" in RENDER_TIMEOUT_TEXTS["de"][1]
    assert catalogues["de"] == catalogues["de_DE"]


def test_the_render_timeout_remedy_keeps_its_pronoun_hyphens_together() -> None:
    for source, catalogue in (("fr.json", load_php_catalogues()["fr"]), ("fr.js", _js_catalogue("fr"))):
        remedy = catalogue.get(RENDER_TIMEOUT_REMEDY, "")
        assert isinstance(remedy, str), source
        assert remedy.count(NB_HYPHEN) == 2, source
        assert breakable_hyphen_findings(remedy) == [], source


def test_self_breakable_hyphen_check_fires_on_a_plain_hyphen() -> None:
    assert breakable_hyphen_findings("Enregistrez-le en PDF") == ["Enregistrez-le"]
    assert breakable_hyphen_findings("analysez celui-ci.") == ["celui-ci"]
    assert breakable_hyphen_findings("Enregistrez" + NB_HYPHEN + "le en PDF") == []
    assert breakable_hyphen_findings("celui" + NB_HYPHEN + "ci") == []
    assert breakable_hyphen_findings(RENDER_TIMEOUT_FR_REMEDY) == []
    assert breakable_hyphen_findings("PDF/UA-1 et 2026-114") == []


# -- quick 261129-do6: French pronoun hyphens -----------------------------------------------
#
# Owner decision 29.11.2026 (quick 261129-do6): every breakable pronoun or demonstrative
# hyphen of the user-facing French catalogue is U+2011 NON-BREAKING HYPHEN, so no line
# starts with a stranded pronoun. The apostrophe stays ASCII. A compound word keeps its
# plain hyphen only when it is on FRENCH_PLAIN_HYPHENS with a reason.

FRENCH_NB_HYPHEN_COUNT = 16


def _french_sources() -> list[tuple[str, dict[str, Value]]]:
    """The user-facing French catalogues: php fr.json and fr.js, backend fr.json and fr.js."""
    backend = load_catalogues()
    return [
        ("php/l10n/fr.json", load_php_catalogues()["fr"]),
        ("php/l10n/fr.js", _js_catalogue("fr")),
        ("backend/l10n/fr.json", dict(backend["fr"])),
        ("backend/l10n/fr.js", _js_catalogue("fr", L10N)),
    ]


def _french_texts(catalogue: dict[str, Value]) -> list[str]:
    return [text for value in catalogue.values() for text in forms(value)]


def test_the_french_catalogues_keep_every_pronoun_hyphen_together() -> None:
    findings = []
    for source, catalogue in _french_sources():
        for key, value in catalogue.items():
            for text in forms(value):
                found = breakable_hyphen_findings(text)
                if found:
                    findings.append(f"{source}: {key!r} has {found}")
    assert findings == []


def test_every_plain_french_hyphen_is_on_the_allow_list() -> None:
    for source, catalogue in _french_sources()[:2]:
        words = {word for text in _french_texts(catalogue) for word in plain_hyphen_words(text)}
        assert words == set(FRENCH_PLAIN_HYPHENS), source
    assert set(FRENCH_PLAIN_HYPHENS) == {"peut-être", "En-tête"}


def test_the_french_catalogue_protects_sixteen_hyphens_in_sync() -> None:
    catalogue = load_php_catalogues()["fr"]
    assert _js_catalogue("fr") == catalogue
    for source, table in (("fr.json", catalogue), ("fr.js", _js_catalogue("fr"))):
        count = sum(text.count(NB_HYPHEN) for text in _french_texts(table))
        assert count == FRENCH_NB_HYPHEN_COUNT, source
    for name in ("fr.json", "fr.js"):
        raw = (PHP_L10N / name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), name
        text = raw.decode("utf-8")
        assert "\r" not in text, name
        assert chr(0x2019) not in text, name


def test_self_pronoun_hyphen_check_covers_every_clitic_and_the_allow_list() -> None:
    plain = (
        "Rechargez-la.",
        "Relancez-la plus tard",
        "alignez-les à",
        "Ouvrez-le dans",
        "Divisez-le en",
        "celui-ci",
        "celle-là",
        "allez-y",
        "prenez-en",
        "dites-moi",
        "Voulez-vous",
        "a-t-il",
    )
    for text in plain:
        assert breakable_hyphen_findings(text) != [], text
        assert breakable_hyphen_findings(text.replace("-", NB_HYPHEN)) == [], text
    assert breakable_hyphen_findings("alignez-les à") == ["alignez-les"]
    assert breakable_hyphen_findings("Il est peut-être endommagé") == []
    assert breakable_hyphen_findings("PDF/UA-1 et 2026-114") == []
    assert breakable_hyphen_findings("Rechargez-la", allowed={"Rechargez-la": "test"}) == []
    assert plain_hyphen_words("Il est peut-être endommagé, Enregistrez-le") == ["peut-être", "Enregistrez-le"]
    assert plain_hyphen_words("Enregistrez" + NB_HYPHEN + "le") == []
    assert plain_hyphen_words("PDF/UA-1 et 2026-114") == []


# -- L-02-02: the card and the admin sentences of protection_missing ------------------------
#
# Owner approval 2026-12-11 (plan 02-29, task 2): the card of protection_missing in
# three languages and the new second sentence of the seccomp and Landlock banners
# ("Word and ODT files are not analysed"). The old second sentence ("Analyses run
# with reduced protection") must be gone from every catalogue, otherwise the admin
# would read the state from before the fail closed gate.

PROTECTION_CARD_TITLE = "Word and ODT files cannot be analysed on this server"
PROTECTION_CARD_REMEDY = (
    "A protection for the conversion is missing. "
    "Save the document as PDF and analyse that file, or tell your administrators."
)
PROTECTION_ADMIN_SECCOMP = (
    "Network block for helper processes not available (seccomp). "
    "Word and ODT files are not analysed; PDF files run with reduced protection."
)
PROTECTION_ADMIN_LANDLOCK = (
    "File access restriction for helper processes not available (Landlock). "
    "Word and ODT files are not analysed; PDF files run with reduced protection."
)
# Before plan 02-29 the two lines above ended with this sentence; since the
# owner decision of 2026-12-11 they name the fail closed gate instead (L-02-02).
# The sentence itself is not forbidden, and that is a decision of 2026-12-13: the
# landlock_scope line of L-02-03 carries it again, because an old Landlock
# version really does leave every analysis running, only with less protection.
# What must never come back are the two old lines themselves.
OLD_ADMIN_SECOND_SENTENCE = "Analyses run with reduced protection."
OLD_ADMIN_LINES = (
    f"Network block for helper processes not available (seccomp). {OLD_ADMIN_SECOND_SENTENCE}",
    f"File access restriction for helper processes not available (Landlock). {OLD_ADMIN_SECOND_SENTENCE}",
)
PROTECTION_TEXTS: dict[str, tuple[str, str, str, str]] = {
    "de": (
        "Word- und ODT-Dateien lassen sich auf diesem Server nicht analysieren",
        (
            "Ein Schutz für die Umwandlung fehlt. Das Dokument als PDF speichern und diese Datei analysieren, "
            "oder die Verwaltung informieren."
        ),
        (
            "Netzsperre für Hilfsprozesse nicht verfügbar (seccomp). Word- und ODT-Dateien werden nicht analysiert, "
            "PDF-Dateien laufen mit geminderter Schutzwirkung."
        ),
        (
            "Dateizugriffssperre für Hilfsprozesse nicht verfügbar (Landlock). "
            "Word- und ODT-Dateien werden nicht analysiert, PDF-Dateien laufen mit geminderter Schutzwirkung."
        ),
    ),
    "en": (PROTECTION_CARD_TITLE, PROTECTION_CARD_REMEDY, PROTECTION_ADMIN_SECCOMP, PROTECTION_ADMIN_LANDLOCK),
    "fr": (
        "Les fichiers Word et ODT ne peuvent pas être analysés sur ce serveur",
        (
            "Une protection pour la conversion est absente. Enregistrez le document en PDF et analysez ce fichier, "
            "ou informez votre administration."
        ),
        (
            "Blocage réseau des processus auxiliaires indisponible (seccomp). "
            "Les fichiers Word et ODT ne sont pas analysés, les PDF fonctionnent avec une protection réduite."
        ),
        (
            "Restriction d'accès aux fichiers des processus auxiliaires indisponible (Landlock). "
            "Les fichiers Word et ODT ne sont pas analysés, les PDF fonctionnent avec une protection réduite."
        ),
    ),
}
PROTECTION_TEXTS["de_DE"] = PROTECTION_TEXTS["de"]
PROTECTION_KEYS = (
    PROTECTION_CARD_TITLE,
    PROTECTION_CARD_REMEDY,
    PROTECTION_ADMIN_SECCOMP,
    PROTECTION_ADMIN_LANDLOCK,
)


def protection_findings(catalogue: dict[str, Value], language: str) -> list[str]:
    """Every one of the four keys missing, empty, or left in English where it must be translated."""
    findings = []
    for key, wanted in zip(PROTECTION_KEYS, PROTECTION_TEXTS[language], strict=True):
        value = catalogue.get(key)
        if not isinstance(value, str) or not value.strip():
            findings.append(f"{language}: {key!r} is missing or empty")
            continue
        if value != wanted:
            findings.append(f"{language}: {key!r} is {value!r}, expected {wanted!r}")
        if language != "en" and value == key:
            findings.append(f"{language}: {key!r} is still the English source text")
    return findings


def old_admin_findings(catalogue: dict[str, Value], source: str) -> list[str]:
    """One of the two old admin lines back as a key, or the old second sentence back in a reworded value."""
    findings = [f"{source}: the old line {key!r} is still a key" for key in OLD_ADMIN_LINES if key in catalogue]
    findings += [
        f"{source}: {key!r} still carries the old second sentence"
        for key in (PROTECTION_ADMIN_SECCOMP, PROTECTION_ADMIN_LANDLOCK)
        if OLD_ADMIN_SECOND_SENTENCE in " ".join(forms(catalogue.get(key, "")))
    ]
    return findings


def test_the_protection_missing_card_and_admin_lines_are_in_every_language() -> None:
    vue = (PHP_ROOT / "src" / "ReviewPlaceholder.vue").read_text(encoding="utf-8")
    assert "case 'protection_missing':" in vue
    case = vue[vue.index("case 'protection_missing':") :]
    case = case[: case.index("default:")]
    assert f"'{PROTECTION_CARD_TITLE}'" in case
    assert f"'{PROTECTION_CARD_REMEDY}'" in case
    admin = (PHP_ROOT / "templates" / "admin.php").read_text(encoding="utf-8")
    assert PROTECTION_ADMIN_SECCOMP in admin
    assert PROTECTION_ADMIN_LANDLOCK in admin
    for line in OLD_ADMIN_LINES:
        assert line not in admin

    catalogues = load_php_catalogues()
    findings = []
    for language in PHP_LANGUAGES:
        for source, catalogue in (
            (f"{language}.json", catalogues[language]),
            (f"{language}.js", _js_catalogue(language)),
        ):
            findings += [f"{source} {finding}" for finding in protection_findings(catalogue, language)]
            findings += old_admin_findings(catalogue, source)
    assert findings == []
    assert catalogues["de"] == catalogues["de_DE"]


def test_self_the_old_admin_lines_are_still_caught_after_the_narrowing() -> None:
    """Positive control of the gate narrowed in plan 02-27.

    Plan 02-29 forbade the sentence "Analyses run with reduced protection."
    anywhere in admin.php and in every catalogue value. The landlock_scope line
    of L-02-03 carries that sentence again (owner 2026-12-13), so the gate names
    the two old lines instead of the bare sentence. Without this control the
    narrowing could have switched the gate off unnoticed.
    """
    assert old_admin_findings({}, "de.json") == []
    back: dict[str, Value] = {OLD_ADMIN_LINES[1]: "egal"}
    assert old_admin_findings(back, "de.json") == [f"de.json: the old line {OLD_ADMIN_LINES[1]!r} is still a key"]
    stale: dict[str, Value] = {PROTECTION_ADMIN_SECCOMP: f"Netzsperre fehlt. {OLD_ADMIN_SECOND_SENTENCE}"}
    assert old_admin_findings(stale, "fr.js") == [
        f"fr.js: {PROTECTION_ADMIN_SECCOMP!r} still carries the old second sentence"
    ]
    # And the new line is allowed to use the sentence: that is the whole point.
    assert OLD_ADMIN_SECOND_SENTENCE in SCOPE_TEXTS["en"][SCOPE_LINE]
    assert old_admin_findings({SCOPE_LINE: SCOPE_TEXTS["en"][SCOPE_LINE]}, "en.json") == []


def test_self_the_protection_check_fires_on_a_dropped_and_on_an_untranslated_key() -> None:
    good: dict[str, Value] = dict(zip(PROTECTION_KEYS, PROTECTION_TEXTS["de"], strict=True))
    assert protection_findings(good, "de") == []
    dropped = {key: value for key, value in good.items() if key != PROTECTION_CARD_TITLE}
    assert protection_findings(dropped, "de") == [f"de: {PROTECTION_CARD_TITLE!r} is missing or empty"]
    empty: dict[str, Value] = {**good, PROTECTION_CARD_TITLE: "  "}
    assert protection_findings(empty, "de") == [f"de: {PROTECTION_CARD_TITLE!r} is missing or empty"]
    english: dict[str, Value] = {**good, PROTECTION_CARD_TITLE: PROTECTION_CARD_TITLE}
    assert len(protection_findings(english, "de")) == 2
    assert protection_findings(dict(zip(PROTECTION_KEYS, PROTECTION_TEXTS["en"], strict=True)), "en") == []


def test_the_too_large_card_keeps_its_text_for_the_pixel_check() -> None:
    # Owner 28.11.2026: the pixel pre-check answers too_large with the existing text.
    vue = (PHP_ROOT / "src" / "ReviewPlaceholder.vue").read_text(encoding="utf-8")
    assert f"'{TOO_LARGE_REMEDY}'" in vue
    assert load_php_catalogues()["en"][TOO_LARGE_REMEDY] == TOO_LARGE_REMEDY


# -- L-02-07: the note of the dropped owner protection ---------------------------------------
#
# Owner approval 2026-12-12 (plan 02-30, task 2, group 8 of 02-TEXTS.md): three
# sentences, wording unchanged in all three languages. The note sits on the review
# page, only in status review, as a second info card behind the macro note, and
# only when the container reported owner_protection_dropped with the review.
# The four strings below are typed by hand on purpose: reading them out of the
# catalogue would check the catalogue against itself.

OWNER_PROTECTION_NOTE = (
    "The copy does not carry the print, copy and change restrictions of the original. "
    "Set them again in the copy before handing it out. The original stays unchanged."
)
OWNER_PROTECTION_TEXTS: dict[str, str] = {
    "de": (
        "Die Kopie übernimmt die Druck-, Kopier- und Änderungssperren des Originals nicht. "
        "Diese Sperren vor der Herausgabe in der Kopie neu setzen. Das Original bleibt unverändert."
    ),
    "en": OWNER_PROTECTION_NOTE,
    "fr": (
        "La copie ne reprend pas les restrictions d'impression, de copie et de modification "
        "de l'original. Redéfinissez ces restrictions dans la copie avant de la transmettre. "
        "L'original reste inchangé."
    ),
}
OWNER_PROTECTION_TEXTS["de_DE"] = OWNER_PROTECTION_TEXTS["de"]


def owner_protection_findings(catalogue: dict[str, Value], language: str) -> list[str]:
    """The note missing, empty, reworded, or left in English where it must be translated."""
    findings = []
    wanted = OWNER_PROTECTION_TEXTS[language]
    value = catalogue.get(OWNER_PROTECTION_NOTE)
    if not isinstance(value, str) or not value.strip():
        findings.append(f"{language}: the owner protection note is missing or empty")
        return findings
    if value != wanted:
        findings.append(f"{language}: the note is {value!r}, expected {wanted!r}")
    if language != "en" and value == OWNER_PROTECTION_NOTE:
        findings.append(f"{language}: the note is still the English source text")
    return findings


def test_the_owner_protection_note_is_in_every_language() -> None:
    catalogues = load_php_catalogues()
    findings = []
    for language in PHP_LANGUAGES:
        for source, catalogue in (
            (f"{language}.json", catalogues[language]),
            (f"{language}.js", _js_catalogue(language)),
        ):
            findings += [f"{source} {finding}" for finding in owner_protection_findings(catalogue, language)]
    assert findings == []
    assert catalogues["de"] == catalogues["de_DE"]
    # The brevity rule is the owner's decision of 12.12.2026: three sentences,
    # inside the hard limit. Measured here so a later reword cannot slip past it.
    for language in PHP_LANGUAGES:
        text = OWNER_PROTECTION_TEXTS[language]
        assert brevity_findings(text) == [], language
        assert len(SENTENCE_END.findall(text)) == 3, language
    assert french_spacing_findings(OWNER_PROTECTION_TEXTS["fr"]) == []
    assert breakable_hyphen_findings(OWNER_PROTECTION_TEXTS["fr"]) == []


def test_the_owner_protection_note_sits_behind_the_macro_note_on_the_review_page() -> None:
    vue = (PHP_ROOT / "src" / "ReviewPlaceholder.vue").read_text(encoding="utf-8")
    macro = vue.index('v-if="job.macrosRemoved"')
    note = vue.index('v-if="job.ownerProtectionDropped"')
    # The component holds two action blocks; the one of the ready state is the
    # first that follows the note, and the note has to stand before it.
    actions = vue.index('class="pii-review__actions"', macro)
    # Order on the page: macro note, owner protection note, then the buttons.
    assert macro < note < actions
    card = vue[note : vue.index("</NcNoteCard>", note)]
    assert 'type="info"' in card
    assert f"'{OWNER_PROTECTION_NOTE}'" in card
    # Only in status review: the card lives inside the isReady block, and that
    # block is the one that ends after the action buttons.
    ready = vue.index('<template v-if="isReady">')
    assert ready < macro < note
    assert "ownerProtectionDropped" in vue[ready:actions]
    # The field has to travel three ways, otherwise the card stays dark: the
    # type, the initial state and the answer of the status route.
    assert "ownerProtectionDropped: boolean" in vue
    assert "ownerProtectionDropped: start.ownerProtectionDropped === true" in vue
    assert "job.ownerProtectionDropped = data.ownerProtectionDropped === true" in vue


def test_self_the_owner_protection_check_fires_on_a_dropped_and_on_an_untranslated_note() -> None:
    good: dict[str, Value] = {OWNER_PROTECTION_NOTE: OWNER_PROTECTION_TEXTS["de"]}
    assert owner_protection_findings(good, "de") == []
    assert owner_protection_findings({}, "de") == ["de: the owner protection note is missing or empty"]
    assert owner_protection_findings({OWNER_PROTECTION_NOTE: "  "}, "de") == [
        "de: the owner protection note is missing or empty"
    ]
    english: dict[str, Value] = {OWNER_PROTECTION_NOTE: OWNER_PROTECTION_NOTE}
    assert len(owner_protection_findings(english, "de")) == 2
    reworded: dict[str, Value] = {OWNER_PROTECTION_NOTE: "Die Kopie übernimmt die Sperren nicht."}
    assert len(owner_protection_findings(reworded, "de")) == 1
    assert owner_protection_findings({OWNER_PROTECTION_NOTE: OWNER_PROTECTION_NOTE}, "en") == []
    # Dropping the third sentence must be caught, that is the owner's decision.
    without_third: dict[str, Value] = {
        OWNER_PROTECTION_NOTE: (
            "Die Kopie übernimmt die Druck-, Kopier- und Änderungssperren des Originals nicht. "
            "Diese Sperren vor der Herausgabe in der Kopie neu setzen."
        )
    }
    assert len(owner_protection_findings(without_third, "de")) == 1


# -- L-02-09: the card of protection_broken ---------------------------------------------------
#
# Owner approval 2026-12-12 (plan 02-31, task 2, "Freigeben"): exit 71 of a child
# (an offered protection layer could not be loaded) has its own card. The text
# names no layer, no exit code and no host (T-02-74); the technical word stays in
# the admin notice of group 6. The card sits directly after render_timeout.

BROKEN_CARD_TITLE = "The analysis is not possible right now"
BROKEN_CARD_REMEDY = (
    "A protection for the analysis could not be started. "
    "Tell your administrators and analyse the file again afterwards."
)
BROKEN_TEXTS: dict[str, tuple[str, str]] = {
    "de": (
        "Die Analyse ist gerade nicht möglich",
        (
            "Ein Schutz für die Analyse ließ sich nicht starten. "
            "Die Verwaltung informieren und die Datei danach neu analysieren."
        ),
    ),
    "en": (BROKEN_CARD_TITLE, BROKEN_CARD_REMEDY),
    "fr": (
        "L'analyse n'est pas possible pour le moment",
        "Une protection de l'analyse n'a pas pu démarrer. Informez votre administration, puis relancez l'analyse.",
    ),
}
BROKEN_TEXTS["de_DE"] = BROKEN_TEXTS["de"]
BROKEN_KEYS = (BROKEN_CARD_TITLE, BROKEN_CARD_REMEDY)
# T-02-74: words the user text must not carry in any language.
BROKEN_FORBIDDEN = ("seccomp", "landlock", "jail", "71", "exit", "kernel", "host")


def broken_findings(catalogue: dict[str, Value], language: str) -> list[str]:
    """Each of the two keys missing, empty, reworded, left in English or naming the layer."""
    findings = []
    for key, wanted in zip(BROKEN_KEYS, BROKEN_TEXTS[language], strict=True):
        value = catalogue.get(key)
        if not isinstance(value, str) or not value.strip():
            findings.append(f"{language}: {key!r} is missing or empty")
            continue
        if value != wanted:
            findings.append(f"{language}: {key!r} is {value!r}, expected {wanted!r}")
        if language != "en" and value == key:
            findings.append(f"{language}: {key!r} is still the English source text")
        named = [word for word in BROKEN_FORBIDDEN if word in value.lower()]
        if named:
            findings.append(f"{language}: {key!r} names {named}")
    return findings


def test_the_protection_broken_card_is_in_every_language() -> None:
    vue = (PHP_ROOT / "src" / "ReviewPlaceholder.vue").read_text(encoding="utf-8")
    assert vue.count("case 'protection_broken':") == 1
    timeout = vue.index("case 'render_timeout':")
    broken = vue.index("case 'protection_broken':")
    # Directly after render_timeout: no other case between the two.
    assert timeout < broken
    assert "case '" not in vue[timeout + len("case 'render_timeout':") : broken]
    case = vue[broken:]
    case = case[: case.index("case '", len("case 'protection_broken':"))]
    assert f"'{BROKEN_CARD_TITLE}'" in case
    assert f"'{BROKEN_CARD_REMEDY}'" in case

    catalogues = load_php_catalogues()
    findings = []
    for language in PHP_LANGUAGES:
        for source, catalogue in (
            (f"{language}.json", catalogues[language]),
            (f"{language}.js", _js_catalogue(language)),
        ):
            findings += [f"{source} {finding}" for finding in broken_findings(catalogue, language)]
    assert findings == []
    assert catalogues["de"] == catalogues["de_DE"]


def test_self_the_protection_broken_check_fires_on_a_dropped_an_untranslated_and_a_named_key() -> None:
    good: dict[str, Value] = dict(zip(BROKEN_KEYS, BROKEN_TEXTS["de"], strict=True))
    assert broken_findings(good, "de") == []
    assert broken_findings(dict(zip(BROKEN_KEYS, BROKEN_TEXTS["en"], strict=True)), "en") == []
    assert broken_findings(dict(zip(BROKEN_KEYS, BROKEN_TEXTS["fr"], strict=True)), "fr") == []
    dropped = {key: value for key, value in good.items() if key != BROKEN_CARD_TITLE}
    assert broken_findings(dropped, "de") == [f"de: {BROKEN_CARD_TITLE!r} is missing or empty"]
    empty: dict[str, Value] = {**good, BROKEN_CARD_TITLE: "  "}
    assert broken_findings(empty, "de") == [f"de: {BROKEN_CARD_TITLE!r} is missing or empty"]
    english: dict[str, Value] = {**good, BROKEN_CARD_REMEDY: BROKEN_CARD_REMEDY}
    assert len(broken_findings(english, "de")) == 2
    named: dict[str, Value] = {**good, BROKEN_CARD_TITLE: "Landlock ließ sich nicht laden (Exit 71)"}
    findings = broken_findings(named, "de")
    assert len(findings) == 2
    assert "['landlock', '71', 'exit']" in findings[1]


# -- L-02-11: the start toast of too_many_conversions -----------------------------------------
#
# Owner approval 2026-12-13 (plan 02-32, task 2, "summe-drei" and "Freigeben"):
# the limit per user refuses a DOCX or ODT start before a job exists, so the
# sentence appears as a start toast like e2e_encrypted (group 2 of 02-TEXTS.md),
# never as a file card. The text names both situations (waiting or failed at the
# time limit) because the limit counts their sum; a text about failed
# conversions alone would be untrue for a batch start.

CONVERSIONS_TOAST = (
    "Several of your documents are still waiting for the analysis or did not finish in time. "
    "Wait until they are done, or save the document as PDF and analyse that file."
)
CONVERSIONS_TEXTS: dict[str, str] = {
    "en": CONVERSIONS_TOAST,
    "de": (
        "Mehrere eigene Dokumente warten noch auf die Analyse oder sind an der Zeitgrenze gescheitert. "
        "Abwarten, bis sie fertig sind, oder das Dokument als PDF speichern und diese Datei analysieren."
    ),
    "fr": (
        "Plusieurs de vos documents attendent encore l'analyse ou n'ont pas abouti dans le temps imparti. "
        "Attendez la fin du traitement, ou enregistrez le document en PDF et analysez ce fichier."
    ),
}
CONVERSIONS_TEXTS["de_DE"] = CONVERSIONS_TEXTS["de"]


def conversions_findings(catalogue: dict[str, Value], language: str) -> list[str]:
    """The toast missing, empty, reworded or left in English where it must be translated."""
    findings = []
    wanted = CONVERSIONS_TEXTS[language]
    value = catalogue.get(CONVERSIONS_TOAST)
    if not isinstance(value, str) or not value.strip():
        findings.append(f"{language}: the conversions toast is missing or empty")
        return findings
    if value != wanted:
        findings.append(f"{language}: the toast is {value!r}, expected {wanted!r}")
    if language != "en" and value == CONVERSIONS_TOAST:
        findings.append(f"{language}: the toast is still the English source text")
    return findings


def test_the_too_many_conversions_toast_is_in_every_language() -> None:
    toast = (PHP_ROOT / "src" / "startToast.ts").read_text(encoding="utf-8")
    assert toast.count("case 'too_many_conversions':") == 1
    start = toast.index("case 'too_many_conversions':")
    case = toast[start : toast.index("default:", start)]
    assert f"'{CONVERSIONS_TOAST}'" in case
    # An error toast stays until it is closed (group 2: the refusal must not vanish).
    assert "ToastType.ERROR" in case

    catalogues = load_php_catalogues()
    findings = []
    for language in PHP_LANGUAGES:
        for source, catalogue in (
            (f"{language}.json", catalogues[language]),
            (f"{language}.js", _js_catalogue(language)),
        ):
            findings += [f"{source} {finding}" for finding in conversions_findings(catalogue, language)]
    assert findings == []
    assert catalogues["de"] == catalogues["de_DE"]
    # Two sentences inside the hard limit, measured here so a reword cannot slip past.
    for language in PHP_LANGUAGES:
        text = CONVERSIONS_TEXTS[language]
        assert brevity_findings(text) == [], language
        assert len(SENTENCE_END.findall(text)) == 2, language
    assert french_spacing_findings(CONVERSIONS_TEXTS["fr"]) == []
    assert breakable_hyphen_findings(CONVERSIONS_TEXTS["fr"]) == []


def test_self_the_conversions_check_fires_on_a_dropped_and_on_an_untranslated_toast() -> None:
    good: dict[str, Value] = {CONVERSIONS_TOAST: CONVERSIONS_TEXTS["de"]}
    assert conversions_findings(good, "de") == []
    assert conversions_findings({CONVERSIONS_TOAST: CONVERSIONS_TOAST}, "en") == []
    # The dropped key is the case the gate exists for.
    assert conversions_findings({}, "de") == ["de: the conversions toast is missing or empty"]
    assert conversions_findings({CONVERSIONS_TOAST: "  "}, "de") == ["de: the conversions toast is missing or empty"]
    english: dict[str, Value] = {CONVERSIONS_TOAST: CONVERSIONS_TOAST}
    assert len(conversions_findings(english, "de")) == 2
    reworded: dict[str, Value] = {CONVERSIONS_TOAST: "Zu viele Umwandlungen. Später erneut versuchen."}
    assert len(conversions_findings(reworded, "de")) == 1


# -- Gruppe 6, the old Landlock version (plan 02-27, L-02-03, AR-02-03) ---------------------

# The two keys of the banner data-sandbox="scope": the line and its remedy. The
# English source text is the key, as everywhere in php/l10n.
SCOPE_LINE = (
    "File access restriction for helper processes outdated (Landlock ABI below 6). "
    "Analyses run with reduced protection."
)
SCOPE_REMEDY = "Run the container on a Linux kernel with Landlock ABI 6 or newer (Linux 6.12 or newer)."
SCOPE_KEYS = (SCOPE_LINE, SCOPE_REMEDY)
SCOPE_TEXTS: dict[str, dict[str, str]] = {
    "en": {SCOPE_LINE: SCOPE_LINE, SCOPE_REMEDY: SCOPE_REMEDY},
    "de": {
        SCOPE_LINE: (
            "Dateizugriffssperre für Hilfsprozesse veraltet (Landlock ABI unter 6). "
            "Analysen laufen mit geminderter Schutzwirkung."
        ),
        SCOPE_REMEDY: (
            "Den Container auf einem Linux-Kernel mit Landlock ABI 6 oder neuer betreiben (Linux 6.12 oder neuer)."
        ),
    },
    "fr": {
        SCOPE_LINE: (
            "Restriction d'accès aux fichiers des processus auxiliaires obsolète "
            "(ABI Landlock inférieure à 6). Les analyses fonctionnent avec une protection réduite."
        ),
        SCOPE_REMEDY: "Exécutez le conteneur sur un noyau Linux avec Landlock ABI 6 ou plus récent "
        "(Linux 6.12 ou plus récent).",
    },
}
SCOPE_TEXTS["de_DE"] = SCOPE_TEXTS["de"]
# How many sentences each of the two values has, measured on 2026-12-13
# (raw/02-27-texts.log): the line two, the remedy one.
SCOPE_SENTENCES = {SCOPE_LINE: 2, SCOPE_REMEDY: 1}


def scope_findings(catalogue: dict[str, Value], language: str) -> list[str]:
    """The two lines missing, empty, reworded, left in English, or naming signal behaviour."""
    findings = []
    for key in SCOPE_KEYS:
        short = key[:40]
        value = catalogue.get(key)
        if not isinstance(value, str) or not value.strip():
            findings.append(f"{language}: {short!r} is missing or empty")
            continue
        wanted = SCOPE_TEXTS[language][key]
        if value != wanted:
            findings.append(f"{language}: {short!r} is {value!r}, expected {wanted!r}")
        if language != "en" and value == key:
            findings.append(f"{language}: {short!r} is still the English source text")
        if "signal" in value.casefold():
            findings.append(f"{language}: {short!r} names signal behaviour")
    return findings


def test_the_landlock_scope_lines_name_no_signal_behaviour() -> None:
    """The two lines of the old Landlock version, and neither says a word about signals.

    Why the signal check (owner approval of 2026-12-13, Variante B): the first
    draft of the line said that signals were not blocked at this ABI. Since
    plan 02-27 Task 1 that would claim more than holds, because the seccomp
    filter of every profile refuses signals out of the jail, only inside the
    window from the own process group to the pid ceiling. Whoever rewords these
    two values has to leave signals out of them, in all four catalogues.
    """
    admin = (PHP_ROOT / "templates" / "admin.php").read_text(encoding="utf-8")
    assert admin.count('data-sandbox="scope"') == 1
    assert admin.count('data-layer="landlock_scope"') == 1
    for key in SCOPE_KEYS:
        assert admin.count(f"$l->t('{key}')") == 1, key

    catalogues = load_php_catalogues()
    findings = []
    for language in PHP_LANGUAGES:
        for source, catalogue in (
            (f"{language}.json", catalogues[language]),
            (f"{language}.js", _js_catalogue(language)),
        ):
            findings += [f"{source} {finding}" for finding in scope_findings(catalogue, language)]
    assert findings == []
    assert catalogues["de"] == catalogues["de_DE"]
    for language in PHP_LANGUAGES:
        for key, sentences in SCOPE_SENTENCES.items():
            text = SCOPE_TEXTS[language][key]
            assert brevity_findings(text) == [], f"{language} {key[:40]!r}"
            assert len(SENTENCE_END.findall(text)) == sentences, f"{language} {key[:40]!r}"
    for key in SCOPE_KEYS:
        assert french_spacing_findings(SCOPE_TEXTS["fr"][key]) == []
        assert breakable_hyphen_findings(SCOPE_TEXTS["fr"][key]) == []


def test_self_the_landlock_scope_lines_name_no_signal_check_fires_on_every_break() -> None:
    good: dict[str, Value] = {key: SCOPE_TEXTS["de"][key] for key in SCOPE_KEYS}
    assert scope_findings(good, "de") == []
    assert scope_findings({key: key for key in SCOPE_KEYS}, "en") == []
    # The dropped and the empty value are the cases the gate exists for.
    assert scope_findings({SCOPE_REMEDY: SCOPE_TEXTS["de"][SCOPE_REMEDY]}, "de") == [
        f"de: {SCOPE_LINE[:40]!r} is missing or empty"
    ]
    assert len(scope_findings({**good, SCOPE_LINE: "   "}, "de")) == 1
    # Still English where it has to be translated: reworded plus untranslated.
    assert len(scope_findings({**good, SCOPE_LINE: SCOPE_LINE}, "de")) == 2
    # A sentence about signals fires, in German and in English, with and without
    # a capital letter: that is the one rule this gate was added for.
    with_signal_de = f"{SCOPE_TEXTS['de'][SCOPE_LINE]} Signale sperrt sie nicht."
    with_signal_en = f"{SCOPE_LINE} It does not block signals."
    assert len(scope_findings({**good, SCOPE_LINE: with_signal_de}, "de")) == 2
    english: dict[str, Value] = {SCOPE_LINE: with_signal_en, SCOPE_REMEDY: SCOPE_REMEDY}
    assert scope_findings(english, "en") == [
        f"en: {SCOPE_LINE[:40]!r} is {with_signal_en!r}, expected {SCOPE_LINE!r}",
        f"en: {SCOPE_LINE[:40]!r} names signal behaviour",
    ]
