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

#: Die Sprachen des Testsatzes; dieselbe Reihe wie ci/corpus/sampling.json.
LANGUAGES: Final = ("de", "en", "fr")
#: Die Anrede je Sprache; die Reihenfolge entscheidet ueber die Ziehung und bleibt fest.
SALUTATIONS: Final = {
    "de": ("Herr", "Frau"),
    "en": ("Mr", "Ms"),
    "fr": ("Monsieur", "Madame"),
}

#: Die Form der Postleitzahl je Sprache.
#:
#: Deutschland fuenfstellig. Fuer das Vereinigte Koenigreich traegt der erzeugte
#: Code den Postleitbereich ZZ, fuer Frankreich die Departementnummer 99: beide
#: stehen in keiner Zustellung (ZZ ist kein Postleitbereich der Royal Mail, 99 ist
#: bei der INSEE der Schluessel fuer das Ausland und kein metropolitanes
#: Departement). Ein amtlich veroeffentlichter Dokumentationsbereich fuer
#: Postleitzahlen liess sich fuer keines der beiden Laender offline nachschlagen;
#: die Festlegung steht deshalb als Projektfestlegung hier und nicht als
#: Behauptung ueber Royal Mail oder La Poste (offene Messung, 04-12-SUMMARY.md).
POSTCODE_SHAPES: Final = {
    "de": r"\d{5}",
    "en": r"ZZ\d{2} \d[A-Z]{2}",
    "fr": r"99\d{3}",
}

#: Die Rufnummernbloecke fuer Dokumentationszwecke je Sprache.
#:
#: Fuer das Vereinigte Koenigreich nennt der Plan die Bereiche von Ofcom fuer
#: Drehbuch und Dokumentation; benutzt wird 01632 960xxx. Fuer Frankreich nennt
#: ARCEP fiktive Nummern; benutzt wird 01 99 00 xx xx. Beide stehen so im Plan
#: 04-12 und liessen sich auf diesem Rechner nicht gegen die Verfuegung der
#: Behoerde halten: offene Messung wie beim deutschen 555er-Block.
PHONE_SHAPES: Final = {
    "de": PHONE_SHAPE,
    "en": r"01632 960\d{3}",
    "fr": r"01 99 00 \d{2} \d{2}",
}

# Bausteine, aus denen Orte und Strassen gebaut werden. Alle Stammsilben nennen die
# Erfindung selbst, damit kein Zusammentreffen mit einem echten Ort entsteht; die
# Sperrliste aus den Quelldokumenten ist die Messung dazu, nicht die Zusicherung.
CITY_STEMS: Final = ("Muster", "Beispiel", "Probe", "Platzhalter", "Fiktiv", "Erfunden", "Vorlage", "Nirgend")
CITY_TAILS: Final = ("hausen", "stadt", "dorf", "berg", "bach", "feld", "brück", "heim")
STREET_STEMS: Final = ("Muster", "Beispiel", "Probe", "Platzhalter", "Vorlage", "Nirgend", "Fiktiv", "Erfunden")
STREET_TAILS: Final = ("straße", "weg", "platz", "allee", "gasse", "ring")

#: Dieselben Bausteine in englischer und franzoesischer Gestalt (Plan 04-12). Jede
#: Stammsilbe nennt die Erfindung selbst, und keine Stammsilbe kommt in zwei
#: Sprachen vor: eine Musterstrasse in einem britischen Bescheid waere das
#: deutsche Dokument in Verkleidung.
CITY_STEMS_EN: Final = ("Example", "Sample", "Pattern", "Placeholder", "Fictional", "Invented", "Template", "Nowhere")
CITY_TAILS_EN: Final = ("ford", "bury", "ton", "ham", "field", "bridge", "minster", "wick")
STREET_TAILS_EN: Final = ("Street", "Road", "Avenue", "Lane", "Close", "Gardens")
CITY_STEMS_FR: Final = ("Exemple", "Modèle", "Essai", "Témoin", "Gabarit", "Fictif", "Nulpart", "Spécimen")
CITY_TAILS_FR: Final = ("ville", "bourg", "court", "mont", "val", "lieu", "pré", "champ")
STREET_TAILS_FR: Final = ("rue", "avenue", "boulevard", "place", "chemin", "impasse")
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

#: Dieselbe Falle in englischer und franzoesischer Amtssprache (Plan 04-12). Eine
#: uebersetzte deutsche Funktionsbezeichnung waere genau die Attrappe, die T-04-33
#: meint: sie misst unsere Uebersetzung und nicht die Sprache.
OFFICES_EN: Final = (
    "Chief Executive",
    "Head of Legal Services",
    "Information Rights Officer",
    "Borough Solicitor",
    "District Judge",
    "Data Protection Officer",
)
OFFICES_FR: Final = (
    "Maire",
    "Directeur général des services",
    "Adjointe au maire",
    "Président du tribunal administratif",
    "Déléguée à la protection des données",
    "Chef du service juridique",
)
OFFICES_OF: Final = {"de": OFFICES, "en": OFFICES_EN, "fr": OFFICES_FR}

#: Die Gerichtszeichen der neutralen Zitierweise von England und Wales.
COURT_SIGNS_EN: Final = ("EWHC", "EWCA", "UKUT")
#: Die Kammern, die in der englischen Zitierweise hinter dem Zeichen stehen.
COURT_DIVISIONS_EN: Final = ("Admin", "QB", "Ch", "Fam", "TCC", "Comm")
#: Die franzoesische Aktenzeichenfalle traegt die Nummer der Rolle, kein Registerzeichen.
COURT_SIGNS_FR: Final = ("RG", "AJ", "CP", "TA", "CA", "QPC")
COURT_SIGNS_OF: Final = {"de": COURT_SIGNS, "en": COURT_SIGNS_EN, "fr": COURT_SIGNS_FR}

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
#: Eine britische Strasse: ein bis drei grossgeschriebene Woerter vor dem Grundwort.
_STREET_EN: Final = re.compile(
    r"\b((?:[A-Z][a-z]+ ){1,3}"
    r"(?:Street|Road|Avenue|Lane|Close|Drive|Way|Place|Court|Crescent|Gardens|Terrace|Square|Row|Hill|Park))\b"
)
#: Ein britischer Ort steht hinter seiner Postleitzahl, und die hat zwei Teile.
_PLACE_AFTER_CODE_EN: Final = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s+\d[A-Z]{2}[,\s]+([A-Z][a-z]+(?:[- ][A-Z][a-z]+)*)")
#: Eine franzoesische Strasse beginnt mit ihrem Grundwort, dann folgen Artikel und Name.
_STREET_FR: Final = re.compile(
    r"\b((?:[Rr]ue|[Aa]venue|[Bb]oulevard|[Pp]lace|[Cc]hemin|[Ii]mpasse|[Aa]ll[ée]e|[Rr]oute|[Qq]uai|[Cc]ours)"
    r"(?:\s+(?:de|du|des|la|le|l'|d'))*\s+[A-Z\u00c0-\u00dd][\w'\u00c0-\u00ff-]+)"
)
#: Ein franzoesischer Ort steht hinter seinem fuenfstelligen Code postal.
_PLACE_AFTER_CODE_FR: Final = re.compile(
    r"\b\d{5}\s+([A-Z\u00c0-\u00dd][a-z\u00e0-\u00ff]+(?:[- ][A-Z\u00c0-\u00dda-z\u00e0-\u00ff]+)*)"
)
#: Je Sprache die Muster, mit denen die Sperrliste aus den Quelldokumenten gezogen wird.
BLOCK_PATTERNS: Final = {
    "de": (_STREET_WORD, _STREET_HYPHEN, _PLACE_AFTER_CODE),
    "en": (_STREET_EN, _PLACE_AFTER_CODE_EN),
    "fr": (_STREET_FR, _PLACE_AFTER_CODE_FR),
}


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


def person(seed: int, origin: str, language: str = "de") -> Person:
    """Vorname und Nachname aus derselben Herkunftsgruppe, dazu die Anrede der Sprache.

    Die Herkunftsgruppe haengt nicht an der Dokumentsprache: ein tuerkischer Name
    in einem britischen Bescheid ist genau der Fall, den die Messung sehen muss
    (Plan 04-12). Die Anrede dagegen haengt an der Sprache, und die Ziehung
    behaelt ihr altes Kennwort, damit der deutsche Pfad Zeichen fuer Zeichen
    derselbe bleibt.
    """
    if origin not in GROUPS:
        raise Refused(f"unbekannte Namensherkunft {origin!r}, die Tabelle kennt {GROUPS}")
    if language not in SALUTATIONS:
        raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")
    draw = _names().draw
    given = draw(origin, 1, seed, kind="given")[0].value
    family = draw(origin, 1, seed, kind="family")[0].value
    salutation = _pick(seed, f"salutation:{origin}", SALUTATIONS[language])
    return Person(given=given, family=family, origin=origin, salutation=salutation)


def person_key(variant: str, who: Person) -> str:
    """Die Kennung von who, wenn variant eine ihrer Formen ist, und sonst eine leere Zeichenkette."""
    return who.key if variant in who.variants else ""


def address(seed: int, blocked: frozenset[str] = frozenset(), language: str = "de") -> Address:
    """Eine erfundene Anschrift; ein Treffer in der Sperrliste wird abgewiesen, nicht nachgebessert.

    Die Bauart der Strasse haengt an der Sprache: das Deutsche setzt das
    Grundwort an die Stammsilbe (Musterstrasse), das Englische stellt es als
    eigenes Wort dahinter (Example Street), das Franzoesische stellt es voran
    (rue Exemple). Eine uebersetzte Anschrift waere an dieser Stelle sofort zu
    erkennen und wuerde die Messung der Sprache zu einer Messung unserer
    Uebersetzung machen (T-04-33).
    """
    if language == "de":
        street = _pick(seed, "street-stem", STREET_STEMS) + _pick(seed, "street-tail", STREET_TAILS)
        city = _pick(seed, "city-stem", CITY_STEMS) + _pick(seed, "city-tail", CITY_TAILS)
        postcode = f"{int(_number(seed, 'postcode', 5)) % 90000 + 10000:05d}"
    elif language == "en":
        street = _pick(seed, "street-stem", CITY_STEMS_EN) + " " + _pick(seed, "street-tail", STREET_TAILS_EN)
        city = _pick(seed, "city-stem", CITY_STEMS_EN) + _pick(seed, "city-tail", CITY_TAILS_EN)
        postcode = f"ZZ{int(_number(seed, 'postcode', 2)) % 100:02d} {int(_number(seed, 'postcode-in', 1)) % 10}"
        postcode += _pick(seed, "postcode-letters", ("AB", "CD", "EF", "GH", "JK", "LM", "NP", "QR"))
    elif language == "fr":
        street = _pick(seed, "street-tail", STREET_TAILS_FR) + " " + _pick(seed, "street-stem", CITY_STEMS_FR)
        city = _pick(seed, "city-stem", CITY_STEMS_FR) + _pick(seed, "city-tail", CITY_TAILS_FR)
        postcode = f"99{int(_number(seed, 'postcode', 3)) % 1000:03d}"
    else:
        raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")
    where = Address(
        street=street,
        number=str(int(_number(seed, "house", 2)) % 97 + 1),
        postcode=postcode,
        city=city,
    )
    for part in (where.street, where.city):
        if fold(part) in blocked:
            raise Refused(f"{part} steht auf der block list der Quelldokumente")
    return where


def domain(seed: int, language: str = "de") -> str:
    """Ein Rechnername im reservierten Namensraum fuer Dokumentation."""
    pools = {"de": (CITY_STEMS, CITY_TAILS), "en": (CITY_STEMS_EN, CITY_TAILS_EN), "fr": (CITY_STEMS_FR, CITY_TAILS_FR)}
    if language not in pools:
        raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")
    stems, tails = pools[language]
    stem = _pick(seed, "domain-stem", stems) + _pick(seed, "domain-tail", tails)
    return f"{_ascii_host(stem)}{EXAMPLE_SUFFIX}"


def _ascii_host(stem: str) -> str:
    """Ein Rechnername traegt nur ASCII; ein Akzent wird auf seinen Grundbuchstaben gelegt."""
    plain = fold(stem)
    out: list[str] = []
    for char in plain:
        if char.isascii() and (char.isalnum() or char == "-"):
            out.append(char)
        else:
            out.append(ASCII_FOLDS.get(char.upper(), "-").lower())
    return "".join(out).strip("-") or "beispiel"


def email(who: Person, seed: int, language: str = "de") -> str:
    """Eine Anschrift im Netz, aus der Kunstperson gebaut und im .example-Raum."""
    local = f"{fold(who.given)}.{fold(who.family)}"
    plain = re.sub(r"[^a-z0-9.]+", "-", local).strip("-.")
    if not plain:
        # Ein Name, von dem nach der ASCII-Waesche nichts uebrig bleibt, bekommt
        # eine Kennung statt einer leeren Anschrift; eine leere waere keine Anschrift.
        plain = f"{ascii_initial(who.given).lower()}.{ascii_initial(who.family).lower()}{_number(seed, 'mail', 3)}"
    return f"{plain}@{domain(seed, language)}"


def phone(seed: int, language: str = "de") -> str:
    """Eine Rufnummer im Dokumentationsblock ihrer Sprache; PHONE_SHAPES haelt die Form fest."""
    if language == "de":
        return f"0{_number(seed, 'phone-area', 4)} {DOCUMENTATION_BLOCK}{_number(seed, 'phone-line', 4)}"
    if language == "en":
        return f"01632 960{_number(seed, 'phone-line', 3)}"
    if language == "fr":
        return f"01 99 00 {_number(seed, 'phone-line', 2)} {_number(seed, 'phone-rest', 2)}"
    raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")


# -- die Sperrliste aus den Quelldokumenten -------------------------------------------------------


def blocklist(texts: Iterable[str], language: str = "de") -> frozenset[str]:
    """Jede Strasse und jeder Ort, die in den uebergebenen Quelltexten wirklich stehen.

    Die Liste wird aus den Quelldokumenten gezogen und nie aus diesem Modul: eine
    erfundene Anschrift gegen erfundene Bausteine zu pruefen waere die Pruefung mit
    dem Muster der Umsetzung. Sie faellt absichtlich zu gross aus (ein Wort wie
    Verwaltungsweg landet darin), weil das die Pruefung nur strenger macht.
    """
    if language not in BLOCK_PATTERNS:
        raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")
    found: set[str] = set()
    for text in texts:
        for pattern in BLOCK_PATTERNS[language]:
            found |= {fold(hit) for hit in pattern.findall(text)}
    return frozenset(found)


# -- die Fallen -----------------------------------------------------------------------------------


def traps(seed: int, language: str = "de") -> tuple[Trap, ...]:
    """Je Fallenart ein Beispiel in der Amtssprache der Sprache, in der Reihenfolge von TRAP_KINDS."""
    return tuple(
        Trap(kind=kind, target=TRAP_TARGETS[kind], text=_trap_text(kind, seed, language)) for kind in TRAP_KINDS
    )


def broken_iban(seed: int, language: str = "de") -> str:
    """Eine IBAN in richtiger Form, deren Mod-97-Pruefung absichtlich nicht aufgeht."""
    country = _iban_country(seed, language)
    good = iban(seed) if language == "de" else iban_of(country, seed)
    for shift in range(1, 100):
        candidate = f"{country}{(int(good[2:4]) + shift) % 100:02d}{good[4:]}"
        if not iban_country_valid(candidate):
            return candidate
    raise Refused("keine Pruefsumme dieser IBAN liess sich brechen")


def _trap_text(kind: str, seed: int, language: str = "de") -> str:
    """Der Satz einer Falle in der Sprache des Dokuments."""
    if language == "de":
        return _trap_text_de(kind, seed)
    if language == "en":
        return _trap_text_en(kind, seed)
    if language == "fr":
        return _trap_text_fr(kind, seed)
    raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")


def _trap_origin(seed: int) -> str:
    """Die Herkunftsgruppe des Amtstraegers einer Falle in EN und FR.

    Der deutsche Pfad zieht hier unveraendert aus der Gruppe de; fuer die beiden
    anderen Sprachen gibt es in der Namenstabelle keine englische oder
    franzoesische Verwaltungsgruppe, und eine feste Gruppe waere eine
    Behauptung ueber die Herkunft von Amtstraegern. Gezogen wird deshalb aus
    allen acht Gruppen.
    """
    return GROUPS[(seed + 7) % len(GROUPS)]


def _trap_text_en(kind: str, seed: int) -> str:
    """Dieselben sechs Fallen in britischer Amtssprache."""
    if kind == "official":
        who = person(seed + 900_000, _trap_origin(seed), "en")
        return f"{_pick(seed, 'office', OFFICES_EN)} {who.full}"
    if kind == "deadline_date":
        day = int(_number(seed, "trap-day", 2)) % 28 + 1
        month = int(_number(seed, "trap-month", 2)) % 12 + 1
        return f"The time limit for an appeal ends on {day} {MONTHS_EN[month - 1]} 2026."
    if kind == "postcode_without_address":
        code = f"ZZ{int(_number(seed, 'trap-code', 2)) % 100:02d}"
        return f"In the delivery area {code} there are {int(_number(seed, 'trap-count', 2)) % 90 + 7} cases open."
    if kind == "iban_bad_checksum":
        return f"The returned debit names {broken_iban(seed, 'en')} as the account."
    if kind == "court_file_number":
        sign = _pick(seed, "court-sign", COURT_SIGNS_EN)
        number = int(_number(seed, "court-second", 4)) % 9000 + 101
        return f"Case No. [2026] {sign} {number} ({_pick(seed, 'court-division', COURT_DIVISIONS_EN)})"
    if kind == "authority_address":
        where = address(seed + 700_000, frozenset(), "en")
        return f"Borough of {where.city}, 1 Town Hall Square, {where.postcode} {where.city}"
    raise Refused(f"unbekannte Fallenart {kind!r}")


def _trap_text_fr(kind: str, seed: int) -> str:
    """Dieselben sechs Fallen in franzoesischer Amtssprache, mit SIRET am Gegenueber."""
    if kind == "official":
        who = person(seed + 900_000, _trap_origin(seed), "fr")
        return f"{_pick(seed, 'office', OFFICES_FR)} {who.full}"
    if kind == "deadline_date":
        day = int(_number(seed, "trap-day", 2)) % 28 + 1
        month = int(_number(seed, "trap-month", 2)) % 12 + 1
        return f"Le délai de recours expire le {day} {MONTHS_FR[month - 1]} 2026."
    if kind == "postcode_without_address":
        code = f"99{int(_number(seed, 'trap-code', 3)) % 1000:03d}"
        count = int(_number(seed, "trap-count", 2)) % 90 + 7
        return f"Dans la zone de distribution {code}, {count} dossiers restent ouverts."
    if kind == "iban_bad_checksum":
        return f"Le rejet de prélèvement désigne le compte {broken_iban(seed, 'fr')}."
    if kind == "court_file_number":
        sign = _pick(seed, "court-sign", COURT_SIGNS_FR)
        first = int(_number(seed, "court-first", 2)) % 12 + 1
        second = int(_number(seed, "court-second", 3)) % 900 + 11
        return f"Dossier {sign} n° {first}/{second:03d}"
    if kind == "authority_address":
        where = address(seed + 700_000, frozenset(), "fr")
        return (
            f"Commune de {where.city}, 1 place de l'Hôtel de Ville, {where.postcode} {where.city}, SIRET {siret(seed)}"
        )
    raise Refused(f"unbekannte Fallenart {kind!r}")


def _trap_text_de(kind: str, seed: int) -> str:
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


# -- die Kennziffern der englischen und der franzoesischen Dokumente (Plan 04-12) ------------------
#
# Ein englisches Dokument traegt keine deutsche Steuer-Identifikationsnummer. Jede
# Regel hier steht nach ihrer Spezifikation, und jede Regel MIT Pruefziffer wird im
# Test gegen eine von Hand gerechnete Zahl und gegen dieselbe Zahl mit einer
# geaenderten Ziffer gehalten. Wo eine Kennziffer nach ihrer Spezifikation gar
# keine Pruefziffer traegt (die National Insurance Number traegt keine), steht hier
# die Regel ueber ihre Form und ihre verbotenen Praefixe, und sie wird gegen jeden
# wirklich erzeugten Wert gehalten, nie gegen eine Stichprobe. Wo eine Pruefziffer
# zwar gilt, aber offline nicht zu belegen war (die britische Steuerkennung UTR und
# die franzoesische Nummer SPI), wird KEINE Pruefziffer behauptet: dann gilt nur die
# Form, und das steht hier und in 04-12-SUMMARY.md als solches.

#: Die Monatsnamen der beiden Sprachen; das Fristdatum einer Falle traegt sie ausgeschrieben.
MONTHS_EN: Final = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
MONTHS_FR: Final = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
MONTHS_OF: Final = {"en": MONTHS_EN, "fr": MONTHS_FR}

#: Die Laenge einer IBAN je Laenderkennung (ISO 13616).
IBAN_LENGTHS: Final = {"DE": 22, "GB": 22, "IE": 22, "FR": 27}
#: Der Aufbau der BBAN je Land: (Buchstaben, Ziffern) in dieser Reihenfolge.
IBAN_BBAN: Final = {
    "DE": ((0, 18),),
    "GB": ((4, 14),),
    "IE": ((4, 14),),
    "FR": ((0, 23),),
}
#: Welche Laenderkennungen eine Sprache fuehrt; EN fuehrt GB und IE (Plan 04-12).
IBAN_COUNTRIES: Final = {"de": ("DE",), "en": ("GB", "IE"), "fr": ("FR",)}

#: Die Buchstaben, die am ersten und am zweiten Platz einer NINO nicht stehen duerfen.
NINO_FIRST_FORBIDDEN: Final = "DFIQUV"
NINO_SECOND_FORBIDDEN: Final = "DFIOQUV"
#: Die Praefixe, die als Ganzes nicht vergeben werden.
NINO_FORBIDDEN_PREFIXES: Final = ("BG", "GB", "KN", "NK", "NT", "TN", "ZZ")
#: Der Endbuchstabe einer NINO.
NINO_SUFFIXES: Final = "ABCD"
#: Die gedruckte Form: zwei Buchstaben, drei Ziffernpaare, ein Endbuchstabe.
NINO_SHAPE: Final = r"[A-Z]{2} \d{2} \d{2} \d{2} [A-D]"

#: Die Form der britischen Steuerkennung (Unique Taxpayer Reference), nur die Form.
UTR_SHAPE: Final = r"\d{10}"
#: Die Form der britischen Passnummer; ihre Pruefziffer steht in der maschinenlesbaren Zone.
PASSPORT_SHAPE: Final = r"\d{9}"
#: Die Form der franzoesischen Steuernummer (numéro fiscal, SPI).
SPI_SHAPE: Final = r"\d{13}"
#: Mit welcher Ziffer eine franzoesische Steuernummer beginnt.
SPI_FIRST: Final = "0123"
#: Die Form der franzoesischen Ausweisnummer (carte nationale d'identité).
CNI_SHAPE: Final = r"\d{12}"
#: Die gedruckte Form der franzoesischen Sozialversicherungsnummer mit ihrer Schluesselzahl.
NIR_SHAPE: Final = r"[12] \d{2} \d{2} \d{2} \d{3} \d{3} \d{2}"
#: Die Departements, aus denen eine erzeugte NIR stammt; 2A und 2B (Korsika) brauchen
#: eine eigene Rechnung und bleiben deshalb draussen, statt stillschweigend falsch zu sein.
NIR_DEPARTMENTS: Final = ("13", "31", "33", "34", "44", "59", "67", "69", "75", "78", "92", "93", "94", "06")
#: Die Form eines SIRET: vierzehn Ziffern mit Luhn-Pruefung.
SIRET_SHAPE: Final = r"\d{14}"


def _iban_country(seed: int, language: str) -> str:
    """Die Laenderkennung, die ein Dokument dieser Sprache fuehrt."""
    if language not in IBAN_COUNTRIES:
        raise Refused(f"unbekannte Sprache {language!r}, dieses Modul kennt {LANGUAGES}")
    return _pick(seed, f"iban-country:{language}", IBAN_COUNTRIES[language])


def iban_country_valid(value: str) -> bool:
    """Wahr genau dann, wenn Laenderkennung, Laenge und Mod-97-Pruefung zusammen aufgehen."""
    country = value[:2]
    if country not in IBAN_LENGTHS or len(value) != IBAN_LENGTHS[country]:
        return False
    if not value[2:4].isdigit() or not value[4:].isalnum():
        return False
    return mod97(value) == 1


def iban_of(country: str, seed: int) -> str:
    """Eine IBAN des Landes mit gueltiger Pruefziffer; der Aufbau der BBAN steht in IBAN_BBAN."""
    if country not in IBAN_BBAN:
        raise Refused(f"unbekannte Laenderkennung {country!r}, dieses Modul kennt {tuple(IBAN_BBAN)}")
    bban = ""
    for letters, digits in IBAN_BBAN[country]:
        for at in range(letters):
            bban += _pick(seed, f"iban-letter:{country}:{at}", tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
        bban += _number(seed, f"iban-digits:{country}", digits)
    check = 98 - mod97(f"{country}00{bban}")
    return f"{country}{check:02d}{bban}"


def iban_for(seed: int, language: str) -> str:
    """Die IBAN eines Dokuments dieser Sprache; der deutsche Pfad bleibt bei iban()."""
    return iban(seed) if language == "de" else iban_of(_iban_country(seed, language), seed)


def nino_prefix_valid(prefix: str) -> bool:
    """Wahr genau dann, wenn die beiden ersten Buchstaben einer NINO vergeben werden."""
    if len(prefix) != 2 or not prefix.isalpha() or not prefix.isupper():
        return False
    if prefix[0] in NINO_FIRST_FORBIDDEN or prefix[1] in NINO_SECOND_FORBIDDEN:
        return False
    return prefix not in NINO_FORBIDDEN_PREFIXES


def nino_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form, Praefix und Endbuchstabe einer NINO zusammen aufgehen.

    Eine NINO traegt nach ihrer Spezifikation KEINE Pruefziffer. Diese Pruefung ist
    deshalb eine Pruefung der Form und der Praefixregeln und nicht mehr; sie wird im
    Test gegen jeden wirklich erzeugten Wert gehalten.
    """
    if re.fullmatch(NINO_SHAPE, value) is None:
        return False
    return nino_prefix_valid(value[:2]) and value[-1] in NINO_SUFFIXES


def nino(seed: int) -> str:
    """Eine National Insurance Number in ihrer gedruckten Form."""
    letters = tuple(char for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if char not in NINO_FIRST_FORBIDDEN)
    second = tuple(char for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if char not in NINO_SECOND_FORBIDDEN)
    for round_number in range(100):
        prefix = _pick(seed + round_number, "nino-first", letters) + _pick(seed + round_number, "nino-second", second)
        if nino_prefix_valid(prefix):
            digits = _number(seed, "nino-digits", 6)
            suffix = _pick(seed, "nino-suffix", tuple(NINO_SUFFIXES))
            return f"{prefix} {digits[:2]} {digits[2:4]} {digits[4:]} {suffix}"
    raise Refused("kein erlaubtes NINO-Praefix liess sich aus diesem Seed gewinnen")


def nir_key(first_thirteen: str) -> str:
    """Die Schluesselzahl einer NIR: 97 minus dem Rest der dreizehn Ziffern modulo 97."""
    if len(first_thirteen) != 13 or not first_thirteen.isdigit():
        raise Refused("die Schluesselzahl wird ueber genau dreizehn Ziffern gerechnet")
    return f"{97 - int(first_thirteen) % 97:02d}"


def spaced_nir(digits: str) -> str:
    """Fuenfzehn Ziffern in den Gruppen, in denen ein franzoesisches Formular sie druckt."""
    if len(digits) != 15 or not digits.isdigit():
        raise Refused("eine NIR traegt dreizehn Ziffern und ihre zweistellige Schluesselzahl")
    parts = (digits[0], digits[1:3], digits[3:5], digits[5:7], digits[7:10], digits[10:13], digits[13:])
    return " ".join(parts)


def nir_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form und Schluesselzahl einer NIR zusammen aufgehen."""
    if re.fullmatch(NIR_SHAPE, value) is None:
        return False
    digits = value.replace(" ", "")
    return nir_key(digits[:13]) == digits[13:]


def nir(seed: int, born: str | None = None) -> str:
    """Geschlecht, Geburtsjahr und -monat, Departement, Gemeinde, Ordnungsnummer, Schluesselzahl.

    born traegt ein Geburtsdatum als JJMMTT, so wie _mrz_date und der
    Geburtsblock einer Ausweisnummer es fuehren; damit stimmen
    Versicherungsnummer und Geburtsdatum eines Dokuments ueberein, statt zwei
    verschiedene Tage zu nennen.
    """
    date = born or _mrz_date(seed, "nir-birth")
    sex = _pick(seed, "nir-sex", ("1", "2"))
    first_thirteen = (
        f"{sex}{date[0:2]}{date[2:4]}"
        f"{_pick(seed, 'nir-department', NIR_DEPARTMENTS)}"
        f"{int(_number(seed, 'nir-commune', 3)) % 900 + 100:03d}"
        f"{int(_number(seed, 'nir-order', 3)) % 900 + 100:03d}"
    )
    return spaced_nir(first_thirteen + nir_key(first_thirteen))


def luhn_check(body: str) -> str:
    """Die Pruefziffer nach Luhn: von rechts gelesen wird jede zweite Ziffer verdoppelt."""
    if not body.isdigit():
        raise Refused("die Luhn-Pruefziffer wird ueber Ziffern gerechnet")
    total = 0
    for distance, char in enumerate(reversed(body), start=1):
        value = int(char) * 2 if distance % 2 else int(char)
        total += value - 9 if value > 9 else value
    return str((10 - total % 10) % 10)


def siret_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form und Luhn-Pruefung eines SIRET zusammen aufgehen."""
    if re.fullmatch(SIRET_SHAPE, value) is None:
        return False
    return luhn_check(value[:13]) == value[13]


def siret(seed: int) -> str:
    """Ein SIRET: neun Stellen SIREN, vier Stellen Betriebsstaette, eine Luhn-Pruefziffer."""
    body = _number(seed, "siret-siren", 9) + _number(seed, "siret-nic", 4)
    return body + luhn_check(body)


def utr(seed: int) -> str:
    """Eine britische Steuerkennung: zehn Ziffern, ohne behauptete Pruefziffer."""
    return f"{int(_number(seed, 'utr', 10)) % 9000000000 + 1000000000:010d}"


def utr_valid(value: str) -> bool:
    """Wahr genau dann, wenn die Form stimmt; eine Pruefziffer wird hier nicht behauptet."""
    return re.fullmatch(UTR_SHAPE, value) is not None


def passport(seed: int) -> str:
    """Eine britische Passnummer: neun Ziffern; die Pruefziffer steht in der MRZ, nicht hier."""
    return f"{int(_number(seed, 'passport', 9)) % 900000000 + 100000000:09d}"


def passport_valid(value: str) -> bool:
    return re.fullmatch(PASSPORT_SHAPE, value) is not None


def spi(seed: int) -> str:
    """Eine franzoesische Steuernummer: dreizehn Ziffern, die erste aus SPI_FIRST."""
    return _pick(seed, "spi-first", tuple(SPI_FIRST)) + _number(seed, "spi-rest", 12)


def spi_valid(value: str) -> bool:
    """Wahr genau dann, wenn Form und Anfangsziffer stimmen; keine Pruefziffer behauptet."""
    if re.fullmatch(SPI_SHAPE, value) is None:
        return False
    return value[0] in SPI_FIRST


def cni(seed: int) -> str:
    """Eine franzoesische Ausweisnummer: zwoelf Ziffern, ohne behauptete Pruefziffer."""
    return f"{int(_number(seed, 'cni', 12)) % 900000000000 + 100000000000:012d}"


def cni_valid(value: str) -> bool:
    return re.fullmatch(CNI_SHAPE, value) is not None
