"""Kunstpersonen, pruefziffer-gueltige Kennziffern und die Fallen des Testsatzes (Plan 04-09).

Der Goldstandard dieser Phase steht durch Konstruktion fest: jede Personenstelle
eines Testsatz-Dokuments wird eingesetzt, und was eingesetzt wurde, ist bekannt
(Muster 10 der Phasenrecherche). Dieses Modul liefert das Eingesetzte. Es rechnet
nur, es liest keine Datei ausser der Namenstabelle und es schreibt keine.

Vier Kennziffern tragen eine echte Pruefziffer, damit ein Erkenner sie erkennen
kann und eine Falle mit falscher Pruefsumme sich davon unterscheidet. Jede Regel
steht hier nach ihrer Spezifikation, mit der Quelle im Kommentar, und jede ist im
Test gegen eine von Hand gerechnete Zahl gehalten:

    iban()            ISO 13616 mit ISO 7064 MOD 97-10. Die ersten vier Zeichen
                      wandern ans Ende, Buchstaben werden zu 10 bis 35, der Rest
                      modulo 97 muss 1 sein. Belegbeispiel DE89370400440532013000.
    tax_id()          Steuer-Identifikationsnummer, elf Ziffern, Pruefziffer nach
                      ISO 7064 MOD 11,10. Dazu die deutsche Zusatzregel ueber die
                      ersten zehn Ziffern: genau eine Ziffer kommt zweimal oder
                      dreimal vor, keine andere mehr als einmal, ein Dreier nie in
                      Folge, und die erste Ziffer ist keine Null. Belegbeispiel
                      36574261809.
    id_card()         Ausweisnummer nach ICAO 9303: je Block die Gewichtung 7-3-1
                      im Wechsel, Buchstaben als Wert minus 55, Summe modulo 10.
                      Belegbeispiel T220001293 (Seriennummer T22000129, Ziffer 3).
    social_number()   Rentenversicherungsnummer nach der VKVV-Regel: der Buchstabe
                      wird zu seiner zweistelligen Ordnungszahl, die zwoelf Ziffern
                      werden mit 2 1 2 5 7 1 2 1 2 1 2 1 gewichtet, von jedem
                      Produkt wird die Quersumme genommen, und die Summe dieser
                      Quersummen modulo 10 ist die Pruefziffer.

Gezogen wird nie mit dem Zufallsmodul, sondern ueber einen blake2b-Abzug ueber
Seed und Wert, wie in names.py: derselbe Seed gibt auf jedem Rechner und in jeder
Python-Fassung dieselben Personen.

Erfunden heisst hier geprueft erfunden. Jede Domain endet auf .example (RFC 2606),
jede Anschrift wird aus Bausteinen gebaut, die kein Ortsverzeichnis kennt, und
jede erzeugte Anschrift wird gegen eine Sperrliste gehalten, die aus den
Quelldokumenten selbst gezogen wird (blocklist). Ein Treffer wird abgewiesen und
nicht nachgebessert.
"""

import hashlib
import importlib.util
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any, Final

#: Die acht Namensherkunftsgruppen, in der Reihenfolge, in der der Bericht sie nennt.
#: Hier als eigene Zeile und nicht aus names.py geholt, damit dieses Modul beim Laden
#: keine Datei anfasst; ein Test haelt beide Reihen gegeneinander.
GROUPS: Final = ("de", "tr", "ar_latin", "pl", "ru_latin", "vi", "it", "fr")

#: Die Fallenarten des Plans; jede ist ein erwartetes Fehlalarmziel, nie eine Gold-Spanne.
TRAP_KINDS: Final = (
    "official",
    "deadline_date",
    "postcode_without_address",
    "iban_bad_checksum",
    "court_file_number",
    "authority_address",
)
#: Wohin ein Fehlalarm in dieser Falle gezaehlt wird (metrics.TARGETS ohne no_gold).
TRAP_TARGETS: Final = {kind: ("officials" if kind == "official" else "traps") for kind in TRAP_KINDS}

#: Die Behoerdenkennbuchstaben, mit denen eine deutsche Ausweisnummer beginnt.
AUTHORITY_LETTERS: Final = "CFGHJKLMNPRTVWXYZ"
#: Zweistellige Bereichsnummern, wie die Regionaltraeger der Rentenversicherung sie fuehren.
#: Die Pruefziffer haengt nicht daran, ob eine Nummer wirklich vergeben ist, und welche
#: vergeben sind, liess sich offline nicht nachschlagen: als offene Messung vermerkt.
AREA_NUMBERS: Final = ("02", "09", "11", "19", "23", "26", "38", "42", "53", "60", "65", "78", "80", "89")
#: Die Gewichte der VKVV-Pruefziffer, in der Reihenfolge der zwoelf Ziffern.
SOCIAL_WEIGHTS: Final = (2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1)
#: Die Gewichte von ICAO 9303, im Wechsel ueber den ganzen Block.
ICAO_WEIGHTS: Final = (7, 3, 1)

#: Der reservierte Namensraum fuer Dokumentation (RFC 2606, Abschnitt 2).
EXAMPLE_SUFFIX: Final = ".example"
#: Der 555er-Block, den ci/make_fixtures.py fuer erfundene Rufnummern gesetzt hat.
#: Deutschland veroeffentlicht keinen amtlichen Dokumentationsblock, der sich
#: offline nachschlagen liesse; diese Festlegung wird deshalb fortgefuehrt und
#: hier nachgehalten statt behauptet (siehe 04-09-SUMMARY.md, offene Messung).
DOCUMENTATION_BLOCK: Final = "555"
PHONE_SHAPE: Final = r"0\d{4} 555\d{4}"

# Bausteine, aus denen Orte und Strassen gebaut werden. Alle Stammsilben nennen die
# Erfindung selbst, damit kein Zusammentreffen mit einem echten Ort entsteht; die
# Sperrliste aus den Quelldokumenten ist die Messung dazu, nicht die Zusicherung.
CITY_STEMS: Final = ("Muster", "Beispiel", "Probe", "Platzhalter", "Fiktiv", "Erfunden", "Vorlage", "Nirgend")
CITY_TAILS: Final = ("hausen", "stadt", "dorf", "berg", "bach", "feld", "brück", "heim")
STREET_STEMS: Final = ("Muster", "Beispiel", "Probe", "Platzhalter", "Vorlage", "Nirgend", "Fiktiv", "Erfunden")
STREET_TAILS: Final = ("straße", "weg", "platz", "allee", "gasse", "ring")
#: Die Amtsbezeichnungen der Amtstraeger-Falle; eine Funktion, nie eine Privatperson.
OFFICES: Final = (
    "Oberbürgermeisterin",
    "Amtsleiter",
    "Stadtbaurat",
    "Leiterin des Rechtsamts",
    "Vorsitzender Richter",
    "Datenschutzbeauftragte",
)
#: Die Gerichte der Aktenzeichen-Falle, mit dem Registerzeichen, das sie wirklich fuehren.
COURT_SIGNS: Final = ("BvR", "B", "C", "AZR", "KR", "Sa")

HERE: Final = Path(__file__).resolve().parent
NAMES_MODULE: Final = "names"

_MARK: Final = "Mn"
#: Buchstaben, die NFKD stehen laesst, weil ihr Strich oder Haken zum Zeichen gehoert.
ASCII_FOLDS: Final = {
    "Đ": "D",
    "Ð": "D",
    "Ø": "O",
    "Ł": "L",
    "Þ": "T",
    "Æ": "A",
    "Œ": "O",
    "Ħ": "H",
    "Ŧ": "T",
    "Ɖ": "D",
    "Ɨ": "I",
    "Ʉ": "U",
}
#: Eine Strasse als zusammengesetztes Wort mit kleingeschriebenem Grundwort.
_STREET_WORD: Final = re.compile(
    r"\b([A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df]{2,}"
    r"(?:stra\u00dfe|strasse|weg|platz|allee|gasse|ring|damm|ufer|chaussee|steig))\b"
)
#: Dieselbe Strasse mit Bindestrich und grossgeschriebenem Grundwort.
_STREET_HYPHEN: Final = re.compile(
    r"\b([A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df]+(?:-[A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df]+)*"
    r"-(?:Stra\u00dfe|Strasse|Weg|Platz|Allee|Gasse|Ring|Damm|Ufer|Chaussee|Steig))\b"
)
#: Ein Ort steht hinter seiner Postleitzahl.
_PLACE_AFTER_CODE: Final = re.compile(
    r"\b\d{5}\s+([A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df]+"
    r"(?:[- ][A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df]+)*)"
)


class Refused(Exception):
    """Etwas sollte erfunden sein und ist es nicht; der Lauf bricht ab, statt nachzubessern."""


@dataclass(frozen=True, slots=True)
class Person:
    """Eine Kunstperson: zwei Namensteile aus derselben Herkunftsgruppe und ihre Anrede."""

    given: str
    family: str
    origin: str
    salutation: str

    @property
    def full(self) -> str:
        return f"{self.given} {self.family}"

    @property
    def formal(self) -> str:
        return f"{self.salutation} {self.family}"

    @property
    def initial(self) -> str:
        return f"{self.family[0]}."

    @property
    def variants(self) -> tuple[str, ...]:
        """Die Formen, in denen diese eine Person in einem Dokument vorkommt."""
        return (self.full, self.formal, self.family, self.initial)

    @property
    def key(self) -> str:
        """Die Kennung dieser Person; sie steht nie in einem Manifest und nie in einem Bericht."""
        return f"{self.origin}:{fold(self.given)}:{fold(self.family)}"


@dataclass(frozen=True, slots=True)
class Address:
    """Eine erfundene Anschrift: Strasse, Hausnummer, Postleitzahl und Ort."""

    street: str
    number: str
    postcode: str
    city: str

    @property
    def line(self) -> str:
        return f"{self.street} {self.number}"

    @property
    def place(self) -> str:
        return f"{self.postcode} {self.city}"


@dataclass(frozen=True, slots=True)
class IdCard:
    """Eine Ausweisnummer mit den drei Bloecken, die ICAO 9303 je mit einer Pruefziffer schliesst."""

    serial: str
    birth: str
    expiry: str

    @property
    def number(self) -> str:
        """Was im Dokument steht: Seriennummer und ihre Pruefziffer."""
        return self.serial + icao_check(self.serial)

    def blocks(self) -> tuple[tuple[str, str], ...]:
        """Je Block der Block selbst und seine Pruefziffer, zuletzt die Gesamtpruefziffer."""
        parts = ((self.serial, icao_check(self.serial)), (self.birth, icao_check(self.birth)))
        parts += ((self.expiry, icao_check(self.expiry)),)
        composite = "".join(block + check for block, check in parts)
        return (*parts, (composite, icao_check(composite)))


@dataclass(frozen=True, slots=True)
class Trap:
    """Eine Falle: erwartetes Fehlalarmziel, nie eine Gold-Spanne."""

    kind: str
    target: str
    text: str


# -- Ziehen: ein Abzug statt eines Zufalls ------------------------------------------------------


def _blocks(seed: int, label: str, count: int) -> bytes:
    """count Bytes aus blake2b ueber Seed und Kennwort; dieselbe Folge auf jedem Rechner."""
    out = bytearray()
    round_number = 0
    while len(out) < count:
        out += hashlib.blake2b(f"{seed}:{label}:{round_number}".encode(), digest_size=64).digest()
        round_number += 1
    return bytes(out[:count])


def _digest(seed: int, value: str) -> bytes:
    return hashlib.blake2b(f"{seed}:{value}".encode(), digest_size=16).digest()


def _pick(seed: int, label: str, pool: Sequence[str]) -> str:
    """Ein Glied des Vorrats, allein aus Seed und Kennwort bestimmt."""
    return pool[int.from_bytes(_blocks(seed, label, 8), "big") % len(pool)]


def _number(seed: int, label: str, count: int) -> str:
    """count Ziffern aus dem Abzug.

    Die Restklasse 256 modulo 10 verzieht die Verteilung um sechs Werte von
    hundert; fuer Testdaten ist das ohne Belang und steht hier, damit die
    Schiefe genannt ist und nicht unbemerkt bleibt.
    """
    return "".join(str(byte % 10) for byte in _blocks(seed, label, count))


def _shuffled(pool: Sequence[str], seed: int, label: str) -> tuple[str, ...]:
    """Dieselbe Menge in einer Reihenfolge, die allein am Seed haengt; gleiche Glieder bleiben getrennt."""
    marked = tuple(enumerate(pool))
    return tuple(item for _, item in sorted(marked, key=lambda pair: _digest(seed, f"{label}:{pair[0]}:{pair[1]}")))


def fold(value: str) -> str:
    """Die Vergleichsform eines Namens: ohne Akzente, ohne Grossschreibung, scharfes s als ss."""
    plain = unicodedata.normalize("NFKD", value)
    return "".join(char for char in plain if unicodedata.category(char) != _MARK).casefold()


def ascii_initial(value: str) -> str:
    """Der Anfangsbuchstabe eines Namens als ASCII-Grossbuchstabe.

    Die Versicherungsnummer kennt an ihrem neunten Platz nur A bis Z, und NFKD
    loest nicht jeden Buchstaben auf: ein durchgestrichenes D (U+0110) bleibt nach
    der Zerlegung stehen, weil der Strich keine kombinierende Marke ist, sondern
    Teil des Zeichens. Gemessen am 19.12.2026 an einem vietnamesischen Nachnamen
    aus der Namenstabelle, der genau damit beginnt. Die Behoerde schreibt an
    dieser Stelle den Grundbuchstaben; ASCII_FOLDS nennt ihn je Zeichen.
    """
    for char in fold(value).upper():
        if char.isascii() and char.isalpha():
            return char
        mapped = ASCII_FOLDS.get(char)
        if mapped is not None:
            return mapped
    raise Refused(f"aus {value!r} laesst sich kein ASCII-Anfangsbuchstabe gewinnen")


# -- die Namenstabelle --------------------------------------------------------------------------


@cache
def _names() -> ModuleType:
    """names.py aus demselben Ordner, geladen ueber seinen Pfad und nicht ueber sys.path."""
    spec = importlib.util.spec_from_file_location(f"ci_corpus_{NAMES_MODULE}", HERE / f"{NAMES_MODULE}.py")
    if spec is None or spec.loader is None:
        raise Refused(f"{NAMES_MODULE}.py konnte nicht geladen werden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table_groups() -> tuple[str, ...]:
    """Die Gruppen, wie names.py sie fuehrt; ein Test haelt sie gegen GROUPS."""
    return tuple(_names().GROUPS)


def name_table() -> tuple[Any, ...]:
    """Die geprueften Zeilen der Namenstabelle; eine kaputte Tabelle ist ein ValueError."""
    return tuple(_names().load())


# -- die Pruefziffern ------------------------------------------------------------------------


def mod97(value: str) -> int:
    """ISO 7064 MOD 97-10 ueber eine IBAN: die ersten vier Zeichen ans Ende, Buchstaben als 10 bis 35.

    Gerechnet wird in Stuecken, damit auch eine lange IBAN ohne grosse Ganzzahl auskommt;
    der Test rechnet denselben Wert zur Gegenprobe in einer einzigen Ganzzahl.
    """
    rearranged = value[4:] + value[:4]
    rest = 0
    for char in rearranged:
        part = str(ord(char.upper()) - 55) if char.isalpha() else char
        if not part.isdigit():
            raise Refused(f"eine IBAN traegt nur Ziffern und Buchstaben, nicht {char!r}")
        rest = (rest * (10 ** len(part)) + int(part)) % 97
    return rest


def iban_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form und Mod-97-Pruefung einer deutschen IBAN aufgehen."""
    if len(value) != 22 or not value.startswith("DE") or not value[2:].isdigit():
        return False
    return mod97(value) == 1


def iban(seed: int) -> str:
    """Eine deutsche IBAN mit gueltiger Pruefziffer: DE, zwei Pruefziffern, acht Bankstellen, zehn Kontostellen."""
    bban = _number(seed, "iban-bank", 8) + _number(seed, "iban-account", 10)
    with_zeros = f"DE00{bban}"
    check = 98 - mod97(with_zeros)
    return f"DE{check:02d}{bban}"


def tax_id_check(first_ten: str) -> str:
    """Die elfte Ziffer der Steuer-Identifikationsnummer nach ISO 7064 MOD 11,10."""
    if len(first_ten) != 10 or not first_ten.isdigit():
        raise Refused("die Pruefziffer wird ueber genau zehn Ziffern gerechnet")
    product = 10
    for char in first_ten:
        total = (int(char) + product) % 10
        product = ((total or 10) * 2) % 11
    return str((11 - product) % 10)


def tax_id_shape_ok(first_ten: str) -> bool:
    """Die deutsche Zusatzregel ueber die ersten zehn Ziffern, ohne die Pruefziffer."""
    if len(first_ten) != 10 or not first_ten.isdigit() or first_ten[0] == "0":
        return False
    counts = {digit: first_ten.count(digit) for digit in set(first_ten)}
    repeated = sorted(count for count in counts.values() if count > 1)
    if len(repeated) != 1 or repeated[0] not in (2, 3):
        return False
    three_in_a_row = any(first_ten[at] == first_ten[at + 1] == first_ten[at + 2] for at in range(8))
    return not three_in_a_row


def tax_id_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form, Zusatzregel und Pruefziffer zugleich aufgehen."""
    if len(value) != 11 or not value.isdigit():
        return False
    return tax_id_shape_ok(value[:10]) and tax_id_check(value[:10]) == value[10]


def tax_id(seed: int) -> str:
    """Elf Ziffern: neun verschiedene, eine davon doppelt, dazu die Pruefziffer."""
    order = _shuffled(tuple("0123456789"), seed, "tax-order")
    kept = list(order[1:])
    body = list(_shuffled((*kept, kept[0]), seed, "tax-body"))
    # Die erste Ziffer darf keine Null sein; Drehen laesst die Menge der Ziffern unberuehrt.
    for _ in range(len(body)):
        if body[0] != "0":
            break
        body = body[1:] + body[:1]
    first_ten = "".join(body)
    if not tax_id_shape_ok(first_ten):
        raise Refused(f"die erzeugten zehn Ziffern halten die Wiederholungsregel nicht: {first_ten}")
    return first_ten + tax_id_check(first_ten)


def icao_check(block: str) -> str:
    """Die Pruefziffer eines Blocks nach ICAO 9303: Gewichte 7-3-1 im Wechsel, Summe modulo 10."""
    total = 0
    for position, char in enumerate(block):
        if char.isdigit():
            value = int(char)
        elif char.isalpha():
            value = ord(char.upper()) - 55
        elif char == "<":
            value = 0
        else:
            raise Refused(f"ein ICAO-Block traegt Ziffern, Buchstaben oder das Fuellzeichen, nicht {char!r}")
        total += value * ICAO_WEIGHTS[position % len(ICAO_WEIGHTS)]
    return str(total % 10)


def id_card_valid(number: str) -> bool:
    """Wahr genau dann, wenn Form und ICAO-Pruefziffer einer Ausweisnummer aufgehen."""
    if len(number) != 10 or number[0] not in AUTHORITY_LETTERS or not number[1:].isdigit():
        return False
    return icao_check(number[:9]) == number[9]


def id_card(seed: int) -> IdCard:
    """Eine Ausweisnummer mit Geburts- und Ablaufblock, jeder Block mit eigener Pruefziffer."""
    serial = _pick(seed, "card-office", tuple(AUTHORITY_LETTERS)) + _number(seed, "card-serial", 8)
    # ICAO 9303 schreibt die Datumsbloecke als JJMMTT, die VKVV-Nummer dagegen als TTMMJJ.
    birth = _mrz_date(seed, "card-birth")
    expiry = f"{int(_number(seed, 'card-expiry-year', 2)) % 10 + 30:02d}1231"
    return IdCard(serial=serial, birth=birth, expiry=expiry)


def _mrz_date(seed: int, label: str) -> str:
    """Ein Datum als JJMMTT, wie ICAO 9303 es im Block fuehrt."""
    day = int(_number(seed, f"{label}-day", 2)) % 28 + 1
    month = int(_number(seed, f"{label}-month", 2)) % 12 + 1
    year = int(_number(seed, f"{label}-year", 2)) % 60 + 40
    return f"{year:02d}{month:02d}{day:02d}"


def social_check(first_eleven: str) -> str:
    """Die Pruefziffer der Rentenversicherungsnummer nach der VKVV-Regel.

    Der Buchstabe wird zu seiner zweistelligen Ordnungszahl (A ist 01, Z ist 26),
    die zwoelf Ziffern werden mit SOCIAL_WEIGHTS gewichtet, von jedem Produkt wird
    die Quersumme genommen, und die Summe dieser Quersummen modulo 10 ist die Ziffer.
    """
    if len(first_eleven) != 11 or not first_eleven[:8].isdigit() or not first_eleven[9:].isdigit():
        raise Refused("die Pruefziffer wird ueber acht Ziffern, einen Buchstaben und zwei Ziffern gerechnet")
    letter = first_eleven[8]
    if not letter.isalpha() or not letter.isupper():
        raise Refused(f"der neunte Platz traegt einen Grossbuchstaben, nicht {letter!r}")
    spelled = f"{first_eleven[:8]}{ord(letter) - 64:02d}{first_eleven[9:]}"
    crossed = sum(
        sum(int(char) for char in str(int(digit) * weight))
        for digit, weight in zip(spelled, SOCIAL_WEIGHTS, strict=True)
    )
    return str(crossed % 10)


def social_number_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form und VKVV-Pruefziffer einer Versicherungsnummer aufgehen."""
    if re.fullmatch(r"\d{8}[A-Z]\d{3}", value) is None:
        return False
    return social_check(value[:11]) == value[11]


def social_number(seed: int, letter: str | None = None) -> str:
    """Bereichsnummer, Geburtsdatum, Anfangsbuchstabe, Seriennummer und Pruefziffer."""
    initial = (letter or _pick(seed, "social-letter", tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ")))[:1].upper()
    if not initial.isalpha() or not initial.isascii():
        raise Refused(f"der Anfangsbuchstabe einer Versicherungsnummer ist ein ASCII-Buchstabe, nicht {initial!r}")
    first_eleven = (
        _pick(seed, "social-area", AREA_NUMBERS)
        + _birth_date(seed, "social-birth")
        + initial
        + _number(seed, "social-serial", 2)
    )
    return first_eleven + social_check(first_eleven)


def _birth_date(seed: int, label: str) -> str:
    """Ein Geburtsdatum als TTMMJJ; Tag hoechstens 28, damit jeder Monat es tragen kann."""
    day = int(_number(seed, f"{label}-day", 2)) % 28 + 1
    month = int(_number(seed, f"{label}-month", 2)) % 12 + 1
    year = int(_number(seed, f"{label}-year", 2)) % 60 + 40
    return f"{day:02d}{month:02d}{year:02d}"


# -- Kunstpersonen, Anschriften, Domains, Rufnummern ----------------------------------------------


def person(seed: int, origin: str) -> Person:
    """Vorname und Nachname aus derselben Herkunftsgruppe, dazu die Anrede."""
    if origin not in GROUPS:
        raise Refused(f"unbekannte Namensherkunft {origin!r}, die Tabelle kennt {GROUPS}")
    draw = _names().draw
    given = draw(origin, 1, seed, kind="given")[0].value
    family = draw(origin, 1, seed, kind="family")[0].value
    salutation = _pick(seed, f"salutation:{origin}", ("Herr", "Frau"))
    return Person(given=given, family=family, origin=origin, salutation=salutation)


def person_key(variant: str, who: Person) -> str:
    """Die Kennung von who, wenn variant eine ihrer Formen ist, und sonst eine leere Zeichenkette."""
    return who.key if variant in who.variants else ""


def address(seed: int, blocked: frozenset[str] = frozenset()) -> Address:
    """Eine erfundene Anschrift; ein Treffer in der Sperrliste wird abgewiesen, nicht nachgebessert."""
    street = _pick(seed, "street-stem", STREET_STEMS) + _pick(seed, "street-tail", STREET_TAILS)
    city = _pick(seed, "city-stem", CITY_STEMS) + _pick(seed, "city-tail", CITY_TAILS)
    where = Address(
        street=street,
        number=str(int(_number(seed, "house", 2)) % 97 + 1),
        postcode=f"{int(_number(seed, 'postcode', 5)) % 90000 + 10000:05d}",
        city=city,
    )
    for part in (where.street, where.city):
        if fold(part) in blocked:
            raise Refused(f"{part} steht auf der block list der Quelldokumente")
    return where


def domain(seed: int) -> str:
    """Ein Rechnername im reservierten Namensraum fuer Dokumentation."""
    stem = _pick(seed, "domain-stem", CITY_STEMS) + _pick(seed, "domain-tail", CITY_TAILS)
    return f"{fold(stem)}{EXAMPLE_SUFFIX}"


def email(who: Person, seed: int) -> str:
    """Eine Anschrift im Netz, aus der Kunstperson gebaut und im .example-Raum."""
    local = f"{fold(who.given)}.{fold(who.family)}"
    plain = re.sub(r"[^a-z0-9.]+", "-", local).strip("-.")
    if not plain:
        # Ein Name, von dem nach der ASCII-Waesche nichts uebrig bleibt, bekommt
        # eine Kennung statt einer leeren Anschrift; eine leere waere keine Anschrift.
        plain = f"{ascii_initial(who.given).lower()}.{ascii_initial(who.family).lower()}{_number(seed, 'mail', 3)}"
    return f"{plain}@{domain(seed)}"


def phone(seed: int) -> str:
    """Eine Rufnummer im Dokumentationsblock; die Form haelt PHONE_SHAPE fest."""
    return f"0{_number(seed, 'phone-area', 4)} {DOCUMENTATION_BLOCK}{_number(seed, 'phone-line', 4)}"


# -- die Sperrliste aus den Quelldokumenten -------------------------------------------------------


def blocklist(texts: Iterable[str]) -> frozenset[str]:
    """Jede Strasse und jeder Ort, die in den uebergebenen Quelltexten wirklich stehen.

    Die Liste wird aus den Quelldokumenten gezogen und nie aus diesem Modul: eine
    erfundene Anschrift gegen erfundene Bausteine zu pruefen waere die Pruefung mit
    dem Muster der Umsetzung. Sie faellt absichtlich zu gross aus (ein Wort wie
    Verwaltungsweg landet darin), weil das die Pruefung nur strenger macht.
    """
    found: set[str] = set()
    for text in texts:
        for pattern in (_STREET_WORD, _STREET_HYPHEN, _PLACE_AFTER_CODE):
            found |= {fold(hit) for hit in pattern.findall(text)}
    return frozenset(found)


# -- die Fallen -----------------------------------------------------------------------------------


def traps(seed: int) -> tuple[Trap, ...]:
    """Je Fallenart ein Beispiel, in der Reihenfolge von TRAP_KINDS."""
    return tuple(Trap(kind=kind, target=TRAP_TARGETS[kind], text=_trap_text(kind, seed)) for kind in TRAP_KINDS)


def broken_iban(seed: int) -> str:
    """Eine IBAN in richtiger Form, deren Mod-97-Pruefung absichtlich nicht aufgeht."""
    good = iban(seed)
    for shift in range(1, 100):
        candidate = f"DE{(int(good[2:4]) + shift) % 100:02d}{good[4:]}"
        if not iban_valid(candidate):
            return candidate
    raise Refused("keine Pruefsumme dieser IBAN liess sich brechen")


def _trap_text(kind: str, seed: int) -> str:
    """Der Satz einer Falle; er traegt nie eine Kunstperson, die im Gold steht."""
    if kind == "official":
        who = person(seed + 900_000, "de")
        return f"{_pick(seed, 'office', OFFICES)} {who.full}"
    if kind == "deadline_date":
        day = int(_number(seed, "trap-day", 2)) % 28 + 1
        month = int(_number(seed, "trap-month", 2)) % 12 + 1
        return f"Die Widerspruchsfrist endet am {day:02d}.{month:02d}.2026."
    if kind == "postcode_without_address":
        code = f"{int(_number(seed, 'trap-code', 5)) % 90000 + 10000:05d}"
        return f"Im Zustellbereich {code} sind {int(_number(seed, 'trap-count', 2)) % 90 + 7} Vorgänge offen."
    if kind == "iban_bad_checksum":
        return f"Die Ruecklastschrift nennt {broken_iban(seed)} als Konto."
    if kind == "court_file_number":
        sign = _pick(seed, "court-sign", COURT_SIGNS)
        first = int(_number(seed, "court-first", 2)) % 12 + 1
        second = int(_number(seed, "court-second", 3)) % 900 + 11
        return f"Az. {first} {sign} {second}/24"
    if kind == "authority_address":
        where = address(seed + 700_000)
        return f"Stadt {where.city}, Rathausplatz 1, {where.postcode} {where.city}"
    raise Refused(f"unbekannte Fallenart {kind!r}")
