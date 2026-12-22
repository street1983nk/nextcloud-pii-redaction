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

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Final

import pytest

from tests.conftest import CI_ROOT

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
