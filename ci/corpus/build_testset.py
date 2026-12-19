"""Der deutsche Teil des Testsatzes: Echtstruktur, Kunstpersonen, Gold durch Konstruktion (Plan 04-09).

usage: python -I ci/corpus/build_testset.py [outdir]

240 deutsche Dokumente ueber vier Formate und sieben Dokumenttypen, 168 im
Entwicklungsteil und 72 im Holdout, die Sollbesetzung je Zelle aus
ci/corpus/sampling.json. Eine Abweichung bricht den Lauf ab und nennt die Zelle.

**Was woher kommt.** Das Quelldokument liefert die Struktur: wie viele Absaetze,
wie lang, mit oder ohne Tabelle, Fussnote und Anlagenverzeichnis. Den Fliesstext
schreibt dieses Modul aus einem geschlossenen Wortschatz, und an jede
Personenstelle tritt eine Kunstperson aus ci/corpus/synth.py. Damit steht der
Goldstandard durch Konstruktion fest (Muster 10), und der woertliche Anteil aus
der Quelle (verbatim_share) wird gemessen statt behauptet: er wird je Dokument
aus dem erzeugten Text gegen den Quelltext gerechnet.

**Wer die Dateien schreibt.** LibreOffice und Tesseract, nie eine Bibliothek, die
das Produkt auch zum Schwaerzen nimmt. odt, docx und die Text-PDF entstehen als
LibreOffice-Export aus einer RTF-Fassung, die dieses Modul schreibt; die Scan-PDF
entsteht aus den von LibreOffice gerenderten Seitenbildern plus der Textebene von
Tesseract. Gemessen am 19.12.2026: der PNG-Export von LibreOffice schreibt genau
die erste Seite, deshalb wird eine Scan-Vorlage je Seite geschrieben und
Tesseract bekommt die Bildliste, nicht ein Bild.

Jeder Aufruf ist ein eigener Prozess mit eigenem Profilverzeichnis, eigenem
Ausgabeordner, eigener Prozessgruppe und harter Zeitgrenze (Muster
ci/convert_corpus.py). Das Profil wird danach geloescht und das Loeschen geprueft:
es kann Reste der eingesetzten Personen tragen (T-04-26).

**Die Positivkontrolle.** Nach dem Schreiben wird der Text der erzeugten Datei
gelesen, und zwar mit einem Leser, der weder die Datei geschrieben hat noch im
Produkt schwaerzt: pdfminer.six fuer PDF, zipfile plus XML fuer docx und odt.
Jede Gold-Spanne muss dort wiederzufinden sein (ci/eval/match.py). Wird eine
nicht gefunden, ist das Dokument ungueltig und wird verworfen, nicht
nachgebessert.

**Das Wortschatz-Tor.** Jedes Wort eines erzeugten Dokuments ist entweder ein Wort
der hier erklaerten Vorlagen oder ein eingesetzter Kunstwert. Ein Wort, das
keines von beidem ist, kann nur aus einer Quelle stammen: der Lauf bricht ab
(T-04-23). Das Tor arbeitet vom erzeugten Text rueckwaerts und nicht mit dem
Muster des Einsetzens.

**Ablage.** Alles ausserhalb des Baums (PII_TESTSET_DIR, Voreinstellung ein Pfad
neben dem Repo). Ins Repo kommt nur ci/corpus/testset_manifest.json: sha256,
Groesse, Schicht, Quellen-Id, public, personal_data, derivative_may_be_published,
verbatim_share und die ZAHL der Gold-Spannen je Kategorie, nie der Gold-Text. Der
Goldstandard liegt als gold.jsonl neben den Dokumenten (T-04-24).

Zeilen im Lauf-Log:

    TESTSET-DOC id=<id> format=<f> doctype=<t> part=<p> spans=<n> traps=<n> bytes=<n> ms=<n> result=<word>
    TESTSET-TOTAL documents=<n> discarded=<n> spans=<n> zones=<n> lines=<n> ms=<n>

Exit 2 fuer falsche Argumente, eine Ablage im Baum, ein fehlendes Werkzeug, eine
fehlende Quelle oder eine verletzte Sollbesetzung; sonst 0.
"""

import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from io import BytesIO, StringIO
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parent.parent
SAMPLING: Final = HERE / "sampling.json"
SOURCES: Final = HERE / "sources.json"
MANIFEST: Final = HERE / "testset_manifest.json"
GOLD: Final = "gold.jsonl"
DOCUMENTS: Final = "documents"

#: Wohin die Dokumente gehen; nie in den Baum.
OUTDIR_ENV: Final = "PII_TESTSET_DIR"
DEFAULT_OUTDIR: Final = REPO_ROOT.parent / "pii-testset"
#: Wo die oeffentlichen Quellen liegen, die ci/corpus/fetch_public.py geholt hat.
CORPUS_ENV: Final = "PII_CORPUS_PUBLIC_DIR"
DEFAULT_CORPUS: Final = REPO_ROOT.parent / "pii-corpus-public"
#: Die beiden fremden Werkzeuge; im Bild stehen sie unter ihren Debian-Pfaden.
SOFFICE_ENV: Final = "PII_SOFFICE"
DEFAULT_SOFFICE: Final = "/usr/bin/soffice"
TESSERACT_ENV: Final = "PII_TESSERACT"
DEFAULT_TESSERACT: Final = "tesseract"
#: Ein eigenes tessdata-Verzeichnis, falls die Sprachdatei nicht neben dem Binary liegt.
TESSDATA_ENV: Final = "PII_TESSDATA_DIR"
OCR_LANGUAGE: Final = "deu"

LANGUAGE: Final = "de"
PARTS: Final = ("development", "holdout")
#: A4 bei 300 Punkten je Zoll; die Messung vom 19.12.2026 lief auf dieser Groesse.
PAGE_PIXELS: Final = (2480, 3508)
#: Wie viele Bloecke hoechstens auf eine Scanseite kommen (gemessen, nicht geraten:
#: mehr passt bei 11 Punkt Schriftgroesse nicht auf eine Seite von A4).
SCAN_BLOCKS_PER_PAGE: Final = 7
SOFFICE_TIMEOUT_S: Final = 300.0
TESSERACT_TIMEOUT_S: Final = 300.0
#: Wie viele Dokumente eine Zelle hoechstens zieht, bis eines die Positivkontrolle besteht.
#: Ein verworfenes Dokument wird nie nachgebessert; an seine Stelle tritt ein neues, sonst
#: faellt die Zelle unter ihre Sollbesetzung und die ganze Zelle waere nicht mehr lesbar.
ATTEMPTS: Final = 5
CHUNK: Final = 1 << 20

#: Format des Testsatzes -> (Exportfilter von LibreOffice, Endung)
EXPORTS: Final = {
    "odt": ("odt:writer8", "odt"),
    "docx": ("docx:MS Word 2007 XML", "docx"),
    "pdf_text": ("pdf:writer_pdf_Export", "pdf"),
}
SCAN_FORMAT: Final = "pdf_scan"
SCAN_SUFFIX: Final = "pdf"

#: Die Kategorien der Gold-Spannen dieses Erzeugers; metrics.Span prueft die Form.
CATEGORIES: Final = (
    "PERSON",
    "STREET",
    "HOUSE_NUMBER",
    "PLZ",
    "CITY",
    "IBAN",
    "TAX_ID",
    "ID_CARD",
    "SOCIAL_NUMBER",
    "EMAIL",
    "PHONE",
    "DATE_OF_BIRTH",
)

# -- die Vorlagen: der ganze Wortschatz dieses Erzeugers ----------------------------------------

HEADER_TEMPLATE: Final = "Vorgang {file_number} · Sachbearbeitung {officer} · Betrifft {family_header}"
ADDRESS_TEMPLATE: Final = "{salutation}\n{person_full}\n{street} {house}\n{postcode} {city}"
HEADINGS: Final = {
    "bescheid": "Bescheid über die Erstattung von Gebühren",
    "ifg_antwort": "Ihr Antrag nach dem Informationsfreiheitsgesetz",
    "urteil": "Beschluss der Kammer in der Verwaltungsstreitsache",
    "ratsvorlage": "Beschlussvorlage für den Hauptausschuss",
    "protokoll": "Niederschrift über die Sitzung des Ausschusses",
    "vermerk": "Aktenvermerk zum Vorgang der Abteilung",
    "buergerbrief": "Ihre Eingabe an die Verwaltung",
}
OPENINGS: Final = {
    "bescheid": "Sehr geehrte {salutation} {family}, Ihr Antrag wird nach Prüfung der Unterlagen beschieden.",
    "ifg_antwort": "Sehr geehrte {salutation} {family}, Ihrem Antrag auf Einsicht in die Unterlagen wird entsprochen.",
    "urteil": "In der Streitsache der {salutation} {family} gegen die Verwaltung ergeht folgender Beschluss.",
    "ratsvorlage": "Der Ausschuss wird gebeten, über die Eingabe der {salutation} {family} zu beschließen.",
    "protokoll": "Anwesend war neben der Verwaltung auch die Antragstellerin {salutation} {family}.",
    "vermerk": "Der Vorgang betrifft die Eingabe der {salutation} {family} an die Abteilung.",
    "buergerbrief": "Sehr geehrte {salutation} {family}, vielen Dank für Ihre Eingabe an die Verwaltung.",
}
BODY_TEMPLATES: Final = (
    "Die Gebühr wird auf das Konto {iban} erstattet; maßgeblich ist der Eingang bei der Kasse.",
    (
        "Für die Bearbeitung wurde die Steuer-Identifikationsnummer {tax_id} herangezogen, "
        "die Versicherungsnummer {social} liegt der Akte bei."
    ),
    "Rückfragen richten Sie bitte an {email} oder an {phone}. {postcode_only}",
    "{deadline} Gegen diese Entscheidung kann innerhalb eines Monats Widerspruch erhoben werden. {court}",
    "Das Geburtsdatum {birth} wurde aus dem vorgelegten Ausweis übernommen und mit der Akte abgeglichen.",
)
FILLER_TEMPLATES: Final = (
    "Die Unterlagen wurden vollständig vorgelegt und in der Akte verzeichnet.",
    "Eine Anhörung hat stattgefunden; der Sachverhalt ist damit abschließend geklärt.",
    "Über den Vorgang wurde nach pflichtgemäßem Ermessen entschieden.",
    "Die Verwaltung hat die Angaben geprüft und keine weiteren Auflagen für erforderlich gehalten.",
    "Weitere Kosten entstehen nicht; die Entscheidung ergeht gebührenfrei.",
)
TABLE_TEMPLATE: Final = "Anlage 1\tKopie des Ausweises {id_card} von {second_full}\nAnlage 2\tKontonachweis {bad_iban}"
ATTACHMENT_TEMPLATE: Final = "Anlagenverzeichnis: Vollmacht von {second_initial}, Schriftsatz von {third_plain}"
FOOTNOTE_TEMPLATE: Final = "Bearbeitet im Amt von {officer}; Rücksprache mit {third_full}."
SIGNATURE_TEMPLATE: Final = "Mit freundlichen Grüßen\n{officer}\n{authority}"

#: Jede Vorlage dieses Moduls; aus ihnen allein wird der erlaubte Wortschatz gebaut.
TEMPLATES: Final = (
    HEADER_TEMPLATE,
    ADDRESS_TEMPLATE,
    TABLE_TEMPLATE,
    ATTACHMENT_TEMPLATE,
    FOOTNOTE_TEMPLATE,
    SIGNATURE_TEMPLATE,
    *HEADINGS.values(),
    *OPENINGS.values(),
    *BODY_TEMPLATES,
    *FILLER_TEMPLATES,
)

_SLOT: Final = re.compile(r"\{([a-z_]+)\}")
_WORD: Final = re.compile(r"[^\W\d_]+", re.UNICODE)
_TAG: Final = re.compile(r"<[^>]+>")
_SENTENCE: Final = re.compile(r"(?<=[.!?])\s+")
#: Ein Satz unter dieser Laenge sagt ueber einen woertlichen Anteil nichts aus.
SENTENCE_FLOOR: Final = 20


class Refused(Exception):
    """Etwas haelt eine Zusage dieses Plans nicht; der Lauf bricht ab, statt nachzubessern."""


# -- die Nachbarmodule --------------------------------------------------------------------------


def _load(name: str, path: Path) -> ModuleType:
    """Ein Modul ueber seinen Pfad, nicht ueber sys.path (Muster ci/zoo/build_ci.py)."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise Refused(f"{path.name} konnte nicht geladen werden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@cache
def synth() -> ModuleType:
    return _load("ci_corpus_synth", HERE / "synth.py")


@cache
def match() -> ModuleType:
    return _load("ci_eval_match", REPO_ROOT / "ci" / "eval" / "match.py")


@cache
def metrics() -> ModuleType:
    return _load("ci_eval_metrics", REPO_ROOT / "ci" / "eval" / "metrics.py")


@cache
def sampling() -> dict[str, Any]:
    return json.loads(SAMPLING.read_text(encoding="utf-8"))


@cache
def source_table() -> dict[str, Any]:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


# -- was aus einer Quelle gelesen wird -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Structure:
    """Was ein Quelldokument an Aufbau hergibt; nie sein Wortlaut."""

    source_id: str
    paragraphs: int
    mean_length: int
    has_table: bool
    has_footnote: bool
    has_attachments: bool
    origin: str = "real"


def pdf_text(data: bytes) -> str:
    """Der Text einer PDF, gelesen mit pdfminer.six.

    Nicht mit dem Schreiber (LibreOffice, Tesseract) und nicht mit der Maschine,
    die im Produkt schwaerzt (PyMuPDF): die Gegenprobe nimmt nie das Muster der
    Umsetzung. Der Glyphenbefund des Spike bleibt damit sichtbar und wird von der
    Toleranz in ci/eval/match.py aufgefangen, statt weggerechnet zu werden.
    """
    from pdfminer.high_level import extract_text_to_fp
    from pdfminer.layout import LAParams

    out = StringIO()
    extract_text_to_fp(BytesIO(data), out, laparams=LAParams())
    return out.getvalue()


def office_text(path: Path) -> str:
    """Der Text eines odt oder docx, gelesen mit zipfile und einer Auszeichnungswaesche.

    Standardbibliothek und bewusst grob: ein Leser fuer eine Positivkontrolle,
    kein Textextraktor. Er liest alle Textteile des Pakets, also auch Kopfzeile,
    Fussnote und Tabelle, und liest damit eher zu viel als zu wenig.
    """
    pieces: list[str] = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".xml") or name.startswith(("_rels", "docProps")):
                continue
            raw = archive.read(name).decode("utf-8", errors="replace")
            pieces.append(html.unescape(_TAG.sub(" ", raw)))
    return "\n".join(pieces)


def source_text(path: Path) -> str:
    """Der Text eines Quelldokuments: PDF ueber pdfminer, ZIP ueber seine XML-Datei."""
    if path.suffix == ".pdf":
        return pdf_text(path.read_bytes())
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            inner = [name for name in archive.namelist() if name.endswith((".xml", ".html", ".htm"))]
            if not inner:
                raise Refused(f"{path.name} traegt keine lesbare Datei")
            raw = archive.read(sorted(inner)[0]).decode("utf-8", errors="replace")
        return html.unescape(_TAG.sub(" ", raw))
    raise Refused(f"{path.name} ist kein Quellformat dieses Erzeugers")


def structure_of(source_id: str, text: str) -> Structure:
    """Der Aufbau eines Quelldokuments in Zahlen; der Wortlaut bleibt draussen."""
    blocks = [part.strip() for part in re.split(r"\n\s*\n", text) if len(part.strip()) >= SENTENCE_FLOOR]
    lengths = [len(block) for block in blocks] or [0]
    lowered = text.casefold()
    return Structure(
        source_id=source_id,
        paragraphs=len(blocks),
        mean_length=sum(lengths) // len(lengths),
        has_table=bool(re.search(r"\t|\|\s", text)) or "tabelle" in lowered,
        has_footnote="fußnote" in lowered or bool(re.search(r"\n\s*\d{1,2}\s+[A-ZÄÖÜ]", text)),
        has_attachments="anlage" in lowered or "anhang" in lowered,
    )


def self_written_structure(doctype: str) -> Structure:
    """Der Aufbau fuer eine Zelle, fuer die die Quellentabelle kein Dokument traegt.

    04-08 hat gezaehlt, dass die oeffentliche Quellentabelle nicht jeden
    Dokumenttyp in jeder Sprache traegt (DE fehlt ratsvorlage). Fuer diese Zellen
    ruht die Zusage Echtstruktur auf dieser selbstverfassten Struktur und ist
    schwaecher; sie steht deshalb mit origin self_written im Manifest.
    """
    return Structure(
        source_id=f"self-written-{LANGUAGE}-{doctype}",
        paragraphs=6,
        mean_length=420,
        has_table=True,
        has_footnote=True,
        has_attachments=True,
        origin="self_written",
    )


# -- der Textbaum eines Dokuments -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Insert:
    """Ein eingesetzter Wert: eine Gold-Spanne, eine Falle oder ein schlichter Fuellwert."""

    text: str
    kind: str
    category: str = ""
    origin: str = ""
    target: str = ""
    trap: str = ""


@dataclass(frozen=True, slots=True)
class Piece:
    """Ein Stueck Text eines Blocks: entweder Vorlagentext oder ein eingesetzter Wert."""

    text: str
    insert: Insert | None = None


@dataclass(frozen=True, slots=True)
class Block:
    """Ein Block des Textbaums: Kopfzeile, Ueberschrift, Absatz, Tabelle, Fussnote, Anlagen."""

    kind: str
    pieces: tuple[Piece, ...]

    @property
    def text(self) -> str:
        return "".join(piece.text for piece in self.pieces)


@dataclass(frozen=True, slots=True)
class Mark:
    """Eine Stelle im erzeugten Text: Gold-Spanne oder Fehlalarmziel."""

    start: int
    end: int
    text: str
    kind: str
    category: str
    origin: str
    target: str
    trap: str


@dataclass(slots=True)
class Draft:
    """Ein Dokument, bevor es eine Datei ist: Bloecke, Marken und der zusammengesetzte Text."""

    doc_id: str
    doctype: str
    fmt: str
    part: str
    structure: Structure
    blocks: tuple[Block, ...]
    marks: tuple[Mark, ...] = field(default_factory=tuple)

    @property
    def text(self) -> str:
        return "\n".join(block.text for block in self.blocks)

    @property
    def gold(self) -> tuple[Mark, ...]:
        return tuple(mark for mark in self.marks if mark.kind == "gold")

    @property
    def zones(self) -> tuple[Mark, ...]:
        return tuple(mark for mark in self.marks if mark.kind == "trap")


def fill(template: str, slots: Mapping[str, Insert | str]) -> tuple[Piece, ...]:
    """Eine Vorlage in Stuecke zerlegen: Vorlagentext und eingesetzte Werte getrennt."""
    pieces: list[Piece] = []
    at = 0
    for found in _SLOT.finditer(template):
        if found.start() > at:
            pieces.append(Piece(template[at : found.start()]))
        value = slots.get(found.group(1))
        if value is None:
            raise Refused(f"die Vorlage nennt den Platz {found.group(1)!r}, den niemand gefuellt hat")
        # Auch ein schlichter Fuellwert ist ein eingesetzter Wert: sonst haelt ihn das
        # Wortschatz-Tor fuer ein fremdes Wort, und das waere ein falscher Alarm.
        held = Insert(text=value, kind="plain") if isinstance(value, str) else value
        pieces.append(Piece(held.text, held))
        at = found.end()
    if at < len(template):
        pieces.append(Piece(template[at:]))
    return tuple(pieces)


def _slots(seed: int, blocked: frozenset[str]) -> dict[str, Insert | str]:
    """Die Werte eines Dokuments: drei Kunstpersonen, ihre Kennziffern und die sechs Fallen."""
    module = synth()
    origins = module.GROUPS
    first = module.person(seed, origins[seed % len(origins)])
    second = module.person(seed + 1, origins[(seed + 3) % len(origins)])
    third = module.person(seed + 2, origins[(seed + 5) % len(origins)])
    where = module.address(seed, blocked)
    card = module.id_card(seed)
    traps = {trap.kind: trap for trap in module.traps(seed)}

    def gold(text: str, category: str, origin: str) -> Insert:
        return Insert(text=text, kind="gold", category=category, origin=origin)

    def trap(kind: str) -> Insert:
        found = traps[kind]
        return Insert(text=found.text, kind="trap", target=found.target, trap=kind)

    return {
        "file_number": f"{seed % 90 + 10}-1-{seed % 900 + 100}/2026",
        "salutation": first.salutation,
        "family_header": gold(first.family, "PERSON", first.origin),
        "person_full": gold(first.full, "PERSON", first.origin),
        "family": gold(first.family, "PERSON", first.origin),
        "street": gold(where.street, "STREET", first.origin),
        "house": gold(where.number, "HOUSE_NUMBER", first.origin),
        "postcode": gold(where.postcode, "PLZ", first.origin),
        "city": gold(where.city, "CITY", first.origin),
        "iban": gold(module.iban(seed), "IBAN", first.origin),
        "tax_id": gold(module.tax_id(seed), "TAX_ID", first.origin),
        "social": gold(module.social_number(seed, module.ascii_initial(first.family)), "SOCIAL_NUMBER", first.origin),
        "email": gold(module.email(first, seed), "EMAIL", first.origin),
        "phone": gold(module.phone(seed), "PHONE", first.origin),
        "birth": gold(_birth_line(card.birth), "DATE_OF_BIRTH", first.origin),
        "id_card": gold(card.number, "ID_CARD", second.origin),
        "second_full": gold(second.full, "PERSON", second.origin),
        "second_initial": gold(second.initial, "PERSON", second.origin),
        "third_plain": gold(third.family, "PERSON", third.origin),
        "third_full": gold(third.full, "PERSON", third.origin),
        "officer": trap("official"),
        "deadline": trap("deadline_date"),
        "postcode_only": trap("postcode_without_address"),
        "bad_iban": trap("iban_bad_checksum"),
        "court": trap("court_file_number"),
        "authority": trap("authority_address"),
    }


def _birth_line(mrz_date: str) -> str:
    """Das JJMMTT eines Ausweisblocks als deutsches Datum."""
    year, month, day = int(mrz_date[:2]), int(mrz_date[2:4]), int(mrz_date[4:6])
    return f"{day:02d}.{month:02d}.19{year:02d}"


def draft(
    doc_id: str,
    doctype: str,
    fmt: str,
    part: str,
    structure: Structure,
    blocked: frozenset[str],
    salt: int = 0,
) -> Draft:
    """Der Textbaum eines Dokuments: Gold in Kopfzeile, Rumpf, Tabelle, Fussnote und Anlagen.

    salt zieht fuer dieselbe Zelle ein anderes Dokument. Das ist kein Nachbessern
    einer verworfenen Datei: die verworfene bleibt verworfen, und an ihre Stelle
    tritt ein neues Dokument, damit die Sollbesetzung der Zelle haelt.
    """
    seed = _seed(doc_id) + salt * 1_000_003
    slots = _slots(seed, blocked)
    fillers = max(0, min(structure.paragraphs - len(BODY_TEMPLATES) - 1, len(FILLER_TEMPLATES)))
    blocks = [
        Block("header", fill(HEADER_TEMPLATE, slots)),
        Block("address", fill(ADDRESS_TEMPLATE, slots)),
        Block("heading", fill(HEADINGS[doctype], slots)),
        Block("paragraph", fill(OPENINGS[doctype], slots)),
    ]
    blocks += [Block("paragraph", fill(template, slots)) for template in BODY_TEMPLATES]
    blocks += [Block("paragraph", fill(template, slots)) for template in FILLER_TEMPLATES[:fillers]]
    blocks.append(Block("footnote", fill(FOOTNOTE_TEMPLATE, slots)))
    blocks.append(Block("table", fill(TABLE_TEMPLATE, slots)))
    blocks.append(Block("attachment", fill(ATTACHMENT_TEMPLATE, slots)))
    blocks.append(Block("signature", fill(SIGNATURE_TEMPLATE, slots)))
    made = Draft(doc_id=doc_id, doctype=doctype, fmt=fmt, part=part, structure=structure, blocks=tuple(blocks))
    made.marks = _marks(made)
    return made


def _marks(made: Draft) -> tuple[Mark, ...]:
    """Je eingesetztem Wert seine Stelle im zusammengesetzten Text des Dokuments."""
    found: list[Mark] = []
    offset = 0
    for block in made.blocks:
        at = offset
        for piece in block.pieces:
            if piece.insert is not None and piece.insert.kind in ("gold", "trap"):
                found.append(
                    Mark(
                        start=at,
                        end=at + len(piece.text),
                        text=piece.text,
                        kind=piece.insert.kind,
                        category=piece.insert.category,
                        origin=piece.insert.origin,
                        target=piece.insert.target,
                        trap=piece.insert.trap,
                    )
                )
            at += len(piece.text)
        offset = at + 1  # der Zeilenumbruch zwischen zwei Bloecken
    return tuple(found)


def _seed(doc_id: str) -> int:
    """Der Seed eines Dokuments: der Ziehungsseed der Schichtung und die Kennung des Dokuments."""
    base = int(sampling()["seed"])
    return base + int.from_bytes(hashlib.blake2b(doc_id.encode(), digest_size=4).digest(), "big")


# -- das Wortschatz-Tor --------------------------------------------------------------------------


@cache
def vocabulary() -> frozenset[str]:
    """Jedes Wort, das in einer Vorlage dieses Moduls steht; der Rest ist fremd."""
    words: set[str] = set()
    for template in TEMPLATES:
        words |= set(_WORD.findall(_SLOT.sub(" ", template)))
    return frozenset(word.casefold() for word in words)


def foreign_words(text: str, inserted: Iterable[str]) -> tuple[str, ...]:
    """Jedes Wort des Textes, das weder in einer Vorlage steht noch ein eingesetzter Wert ist.

    Das Tor arbeitet vom erzeugten Text rueckwaerts: es kennt die Vorlagen und die
    eingesetzten Werte und nennt alles andere. Ein Satz aus einer Quelle kann es
    deshalb nicht passieren, auch wenn er keinen Namen traegt, der wie ein Name
    aussieht (T-04-23).
    """
    rest = text
    for value in sorted({value for value in inserted if value}, key=len, reverse=True):
        rest = rest.replace(value, " ")
    allowed = vocabulary()
    return tuple(word for word in _WORD.findall(rest) if word.casefold() not in allowed)


def verbatim_share(document: str, source: str) -> float:
    """Der Anteil der Saetze des Dokuments, die woertlich auch in der Quelle stehen."""
    sentences = [part.strip() for part in _SENTENCE.split(document) if len(part.strip()) >= SENTENCE_FLOOR]
    if not sentences:
        return 0.0
    folded = synth().fold(re.sub(r"\s+", " ", source))
    taken = sum(1 for part in sentences if synth().fold(re.sub(r"\s+", " ", part)) in folded)
    return round(taken / len(sentences), 4)


# -- RTF: die Vorlage, aus der LibreOffice die Datei macht -----------------------------------------


def rtf_escape(text: str) -> str:
    """Text als RTF: Klammern und Schraegstrich geschuetzt, alles ausserhalb ASCII als \\uN."""
    out: list[str] = []
    for char in text:
        if char in "\\{}":
            out.append("\\" + char)
        elif ord(char) < 128:
            out.append(char)
        else:
            code = ord(char)
            out.append(f"\\u{code - 65536 if code > 32767 else code}?")
    return "".join(out)


def _paragraph(text: str, style: str = "\\fs22") -> str:
    lines = [rtf_escape(line) for line in text.split("\n")]
    return "".join(f"\\pard\\plain\\f0{style}\\sa120 {line}\\par\n" for line in lines)


def _table(text: str) -> str:
    out: list[str] = []
    for line in text.split("\n"):
        cells = [rtf_escape(cell) for cell in line.split("\t")]
        out.append("\\trowd\\trgaph108" + "".join(f"\\cellx{(at + 1) * 4200}" for at in range(len(cells))))
        out.append("".join(f"\\pard\\intbl\\plain\\f0\\fs20 {cell}\\cell" for cell in cells) + "\\row\n")
    return "".join(out)


def rtf_of(blocks: Sequence[Block]) -> str:
    """Eine RTF-Fassung der Bloecke; LibreOffice liest sie als richtiges Writer-Dokument."""
    header = next((block for block in blocks if block.kind == "header"), None)
    body: list[str] = []
    for block in blocks:
        if block.kind == "header":
            continue
        if block.kind == "footnote":
            body.append(
                "{\\super\\chftn}{\\footnote\\pard\\plain\\f0\\fs18{\\super\\chftn} "
                + rtf_escape(block.text)
                + "\\par}\\par\n"
            )
        elif block.kind == "table":
            body.append(_table(block.text))
        elif block.kind == "heading":
            body.append(_paragraph(block.text, "\\fs28\\b"))
        else:
            body.append(_paragraph(block.text))
    head = ""
    if header is not None:
        head = "{\\header\\pard\\plain\\f0\\fs18 " + rtf_escape(header.text) + "\\par}\n"
    return (
        "{\\rtf1\\ansi\\ansicpg1252\\deff0{\\fonttbl{\\f0\\froman\\fcharset0 Liberation Serif;}}\n"
        "\\paperw11906\\paperh16838\\margl1134\\margr1134\\margt1418\\margb1134\n" + head + "".join(body) + "}\n"
    )


def pages_of(blocks: Sequence[Block], per_page: int = SCAN_BLOCKS_PER_PAGE) -> tuple[tuple[Block, ...], ...]:
    """Die Bloecke auf Seiten verteilt; die Kopfzeile steht auf jeder Seite.

    Gemessen am 19.12.2026: der PNG-Export von LibreOffice schreibt genau eine
    Datei, naemlich die erste Seite. Eine Scan-Vorlage wird deshalb je Seite
    geschrieben, und die Aufteilung macht dieser Erzeuger, nicht der Umbruch von
    LibreOffice. Eine Fussnote bleibt bei dem Absatz, der vor ihr steht.
    """
    header = tuple(block for block in blocks if block.kind == "header")
    rest = [block for block in blocks if block.kind != "header"]
    made: list[tuple[Block, ...]] = []
    current: list[Block] = []
    for block in rest:
        if len(current) >= per_page and block.kind != "footnote":
            made.append((*header, *current))
            current = []
        current.append(block)
    if current:
        made.append((*header, *current))
    return tuple(made)


# -- die fremden Werkzeuge -----------------------------------------------------------------------


def tool(name: str, fallback: str) -> str:
    return os.environ.get(name) or fallback


def kill_group(pid: int) -> None:
    if sys.platform == "win32":
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def run_group(argv: Sequence[str], timeout_s: float, env: Mapping[str, str] | None = None) -> str:
    """argv in einer eigenen Prozessgruppe: ok, timeout (Gruppe beendet) oder exit <code>."""
    try:
        process = subprocess.Popen(  # noqa: S603 - festes Kommando, die Pfade kommen aus diesem Skript
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=None if env is None else {**os.environ, **env},
        )
    except OSError as error:
        return f"missing ({type(error).__name__})"
    try:
        code = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_group(process.pid)
        process.wait()
        return "timeout"
    finally:
        kill_group(process.pid)
    return "ok" if code == 0 else f"exit {code}"


def _profile() -> Path:
    return Path(tempfile.mkdtemp(prefix="testset-profile-"))


def _drop_profile(profile: Path) -> None:
    """Das Profil loeschen und das Loeschen pruefen; es kann Reste der Personen tragen (T-04-26)."""
    shutil.rmtree(profile, ignore_errors=True)
    if profile.exists():
        raise Refused(f"das LibreOffice-Profil {profile.name} liess sich nicht loeschen")


def soffice_convert(source: Path, export: str, suffix: str) -> tuple[str, bytes]:
    """Eine Datei durch LibreOffice: eigenes Profil, eigener Ausgabeordner, Zeitgrenze, Profil weg."""
    profile = _profile()
    work = Path(tempfile.mkdtemp(prefix="testset-out-"))
    try:
        argv = [
            tool(SOFFICE_ENV, DEFAULT_SOFFICE),
            "--headless",
            "--norestore",
            "--nolockcheck",
            "--nodefault",
            "--nologo",
            f"-env:UserInstallation=file:///{profile.as_posix().lstrip('/')}",
            "--convert-to",
            export,
            "--outdir",
            str(work),
            str(source),
        ]
        result = run_group(argv, SOFFICE_TIMEOUT_S)
        made = work / f"{source.stem}.{suffix}"
        if result == "ok" and not made.is_file():
            result = "no_output"
        return (result, made.read_bytes() if result == "ok" else b"")
    finally:
        shutil.rmtree(work, ignore_errors=True)
        _drop_profile(profile)


def tesseract_pdf(images: Sequence[Path], work: Path) -> tuple[str, bytes]:
    """Die Seitenbilder als durchsuchbare PDF: Tesseract baut Bild und Textebene."""
    listing = work / "pages.txt"
    listing.write_text("".join(f"{image.as_posix()}\n" for image in images), encoding="utf-8")
    target = work / "scan"
    env = {}
    named = os.environ.get(TESSDATA_ENV)
    if named:
        env["TESSDATA_PREFIX"] = named
    argv = [tool(TESSERACT_ENV, DEFAULT_TESSERACT), str(listing), str(target), "-l", OCR_LANGUAGE, "pdf"]
    result = run_group(argv, TESSERACT_TIMEOUT_S, env=env or None)
    made = target.with_suffix(".pdf")
    if result == "ok" and not made.is_file():
        result = "no_output"
    return (result, made.read_bytes() if result == "ok" else b"")


def write_document(made: Draft, work: Path) -> tuple[str, bytes]:
    """Die Datei eines Dokuments; geschrieben von LibreOffice beziehungsweise von Tesseract."""
    if made.fmt != SCAN_FORMAT:
        export, suffix = EXPORTS[made.fmt]
        source = work / f"{made.doc_id}.rtf"
        source.write_text(rtf_of(made.blocks), encoding="utf-8", newline="\n")
        return soffice_convert(source, export, suffix)
    images: list[Path] = []
    width, height = PAGE_PIXELS
    options = f'png:writer_png_Export:{{"PixelWidth":{{"type":"long","value":{width}}},'
    options += f'"PixelHeight":{{"type":"long","value":{height}}}}}'
    for number, page in enumerate(pages_of(made.blocks), start=1):
        source = work / f"{made.doc_id}-{number:02d}.rtf"
        source.write_text(rtf_of(page), encoding="utf-8", newline="\n")
        result, data = soffice_convert(source, options, "png")
        if result != "ok":
            return (result, b"")
        image = work / f"{made.doc_id}-{number:02d}.png"
        image.write_bytes(data)
        images.append(image)
    if not images:
        return ("no_output", b"")
    return tesseract_pdf(images, work)


def extracted_text(path: Path, fmt: str) -> str:
    """Der Text der erzeugten Datei, gelesen mit einem fremden Leser."""
    if fmt in ("pdf_text", SCAN_FORMAT):
        return pdf_text(path.read_bytes())
    return office_text(path)


# -- der Lauf ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Built:
    """Eine Manifestzeile: alles Nachrechenbare, nie ein Gold-Wert."""

    name: str
    doc_id: str
    sha256: str
    bytes: int
    part: str
    language: str
    format: str
    doctype: str
    source_id: str
    structure_source: str
    derivative_may_be_published: bool
    verbatim_share: float
    personal_data: str
    public: bool
    gold_spans: int
    gold_counts: dict[str, int]
    origin_counts: dict[str, int]
    trap_counts: dict[str, int]
    #: Der wievielte Versuch dieser Zelle diese Datei ist; eine 2 heisst, ein Dokument wurde verworfen.
    attempts: int = 1


@dataclass(frozen=True, slots=True)
class Job:
    """Ein zu bauendes Dokument: Teil, Format, Dokumenttyp und die laufende Nummer in seiner Zelle."""

    part: str
    fmt: str
    doctype: str
    ordinal: int

    @property
    def doc_id(self) -> str:
        return f"{LANGUAGE}-{self.part[:3]}-{self.fmt}-{self.doctype}-{self.ordinal:02d}"

    @property
    def cell(self) -> str:
        """Die gezaehlte Zelle dieses Dokuments; im Holdout ohne den Dokumenttyp (04-08)."""
        return f"{self.part}/{self.fmt}" if self.part == "holdout" else f"{self.part}/{self.fmt}/{self.doctype}"


def jobs() -> tuple[Job, ...]:
    """Jedes Dokument des deutschen Teils, aus der Sollbesetzung von sampling.json gerechnet.

    Der Entwicklungsteil wird nach Sprache mal Format mal Dokumenttyp gezaehlt, der
    Holdout nur nach Sprache mal Format; dort gleicht der Dokumenttyp nur aus und
    laeuft deshalb reihum (strata.holdout_balance_only).
    """
    made: list[Job] = []
    doctypes = tuple(sampling()["doctypes"])
    for part in PARTS:
        plan = sampling()[part]
        per_cell = int(plan["cells"]["documents_per_cell"][LANGUAGE])
        counted_by_doctype = "doctype" in plan["cells"]["axes"]
        for fmt in sampling()["formats"]:
            if counted_by_doctype:
                made += [Job(part, fmt, doctype, number + 1) for doctype in doctypes for number in range(per_cell)]
            else:
                made += [Job(part, fmt, doctypes[number % len(doctypes)], number + 1) for number in range(per_cell)]
    return tuple(made)


def structures(corpus: Path) -> dict[str, list[Structure]]:
    """Je Dokumenttyp die Strukturen der deutschen Quellen, sonst die selbstverfasste."""
    found: dict[str, list[Structure]] = {doctype: [] for doctype in sampling()["doctypes"]}
    for entry in source_table()["documents"]:
        if entry["language"] != LANGUAGE or entry["doctype"] not in found:
            continue
        path = corpus / f"{entry['id']}.{entry['format']}"
        if not path.is_file():
            raise Refused(f"die Quelle {path.name} liegt nicht in {corpus.name}")
        found[entry["doctype"]].append(structure_of(entry["id"], source_text(path)))
    for doctype, holds in found.items():
        if not holds:
            holds.append(self_written_structure(doctype))
    return found


def source_texts(corpus: Path) -> list[str]:
    """Der Text jeder deutschen Quelle; daraus wird die Sperrliste gezogen."""
    texts = []
    for entry in source_table()["documents"]:
        if entry["language"] != LANGUAGE:
            continue
        path = corpus / f"{entry['id']}.{entry['format']}"
        if path.is_file():
            texts.append(source_text(path))
    return texts


def _flag_of(source_id: str) -> bool:
    for entry in source_table()["documents"]:
        if entry["id"] == source_id:
            return bool(entry["derivative_may_be_published"])
    return True  # selbstverfasst: niemand verbietet die Veroeffentlichung der eigenen Struktur


def judge(made: Draft, source: str) -> tuple[str, float, tuple[str, ...]]:
    """personal_data, der gemessene woertliche Anteil und die fremden Woerter des Dokuments."""
    inserted = [piece.insert.text for block in made.blocks for piece in block.pieces if piece.insert is not None]
    foreign = foreign_words(made.text, inserted)
    share = verbatim_share(made.text, source)
    personal = "contains" if foreign else "none"
    return (personal, share, foreign)


def control(made: Draft, text: str) -> tuple[bool, int, tuple[str, ...]]:
    """Die Positivkontrolle: jede Gold-Spanne muss in der erzeugten Datei wiederzufinden sein.

    Zurueck kommen das Urteil, die Zahl der gefundenen Spannen und die KATEGORIEN
    der fehlenden. Der Bericht nennt nie den Wert, nur die Kategorie: so steht im
    Lauf-Log, woran eine Schrift oder eine Texterkennung scheitert, und trotzdem
    kein Gold (T-04-21).
    """
    module = match()
    result = module.positive_control(text, made.gold)
    missing = set(result.missing)
    return (
        bool(result.ok),
        int(result.found),
        tuple(sorted({mark.category for mark in made.gold if module.fingerprint(mark.text) in missing})),
    )


def spans_of(made: Draft) -> tuple[Any, ...]:
    """Die Gold-Spannen als metrics.Span; die Form jeder Spanne wird dort geprueft."""
    span = metrics().Span
    return tuple(
        span(
            doc_id=made.doc_id,
            start=mark.start,
            end=mark.end,
            text=mark.text,
            category=mark.category,
            origin=mark.origin,
            doctype=made.doctype,
            fmt=made.fmt,
            language=LANGUAGE,
            level="E1",
        )
        for mark in made.gold
    )


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(outdir: Path, corpus: Path) -> tuple[list[Built], list[str], int]:
    """Den ganzen deutschen Testsatz bauen: Dateien nach outdir, Manifestzeilen zurueck."""
    plan = structures(corpus)
    blocked = synth().blocklist(source_texts(corpus))
    folder = outdir / DOCUMENTS
    folder.mkdir(parents=True, exist_ok=True)
    gold_lines: list[str] = []
    rows: list[Built] = []
    discarded: list[str] = []
    work = Path(tempfile.mkdtemp(prefix="testset-work-"))
    try:
        for job in jobs():
            held = plan[job.doctype]
            structure = held[(job.ordinal - 1) % len(held)]
            row = None
            for salt in range(ATTEMPTS):
                row = _one(job, structure, blocked, folder, work, gold_lines, corpus, salt)
                if row is not None:
                    break
                discarded.append(f"{job.doc_id}#{salt}")
            if row is not None:
                rows.append(row)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    _write_gold(outdir, gold_lines)
    # gold.jsonl traegt Gold-Spannen UND Fehlalarmziele; eine Zeilenzahl ist deshalb
    # keine Spannenzahl, und die Gesamtzeile nennt beide getrennt statt einer Summe,
    # die wie das eine aussieht und das andere ist.
    return (rows, discarded, len(gold_lines))


def _one(
    job: Job,
    structure: Structure,
    blocked: frozenset[str],
    folder: Path,
    work: Path,
    gold_lines: list[str],
    corpus: Path,
    salt: int = 0,
) -> Built | None:
    """Ein Dokument: bauen, schreiben, Positivkontrolle, Manifestzeile; sonst verwerfen."""
    started = time.monotonic()
    made = draft(job.doc_id, job.doctype, job.fmt, job.part, structure, blocked, salt)
    source = _source_of(structure, corpus)
    personal, share, foreign = judge(made, source)
    if foreign:
        raise Refused(f"{job.doc_id} traegt die fremden Woerter {sorted(set(foreign))[:5]}")
    spans_of(made)  # die Formpruefung jeder Spanne durch metrics.Span
    result, data = write_document(made, work)
    suffix = SCAN_SUFFIX if job.fmt == SCAN_FORMAT else EXPORTS[job.fmt][1]
    name = f"{job.doc_id}.{suffix}"
    if result != "ok" or not data:
        _say(made, 0, result, int((time.monotonic() - started) * 1000))
        return None
    target = folder / name
    target.write_bytes(data)
    ok, found, missing = control(made, extracted_text(target, job.fmt))
    if not ok:
        target.unlink(missing_ok=True)
        reason = "control_failed:" + "+".join(missing)
        _say(made, found, reason, int((time.monotonic() - started) * 1000))
        return None
    gold_lines += _gold_lines(made)
    _say(made, len(made.gold), "ok", int((time.monotonic() - started) * 1000), len(data))
    return Built(
        name=name,
        doc_id=job.doc_id,
        sha256=digest(data),
        bytes=len(data),
        part=job.part,
        language=LANGUAGE,
        format=job.fmt,
        doctype=job.doctype,
        source_id=structure.source_id,
        structure_source=structure.origin,
        derivative_may_be_published=_flag_of(structure.source_id),
        verbatim_share=share,
        personal_data=personal,
        public=_public(personal, share, _flag_of(structure.source_id)),
        gold_spans=len(made.gold),
        gold_counts=_counts(mark.category for mark in made.gold),
        origin_counts=_counts(mark.origin for mark in made.gold),
        trap_counts=_counts(mark.trap for mark in made.zones),
        attempts=salt + 1,
    )


def _public(personal: str, share: float, allowed: bool) -> bool:
    """Wahr genau dann, wenn personal_data unverfaenglich ist und die Rechtslage es traegt."""
    return personal in ("none", "officials_only") and (allowed or share == 0.0)


def _counts(values: Iterable[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for value in values:
        found[value] = found.get(value, 0) + 1
    return dict(sorted(found.items()))


def _source_of(structure: Structure, corpus: Path) -> str:
    if structure.origin != "real":
        return ""
    for entry in source_table()["documents"]:
        if entry["id"] == structure.source_id:
            return source_text(corpus / f"{entry['id']}.{entry['format']}")
    return ""


def _gold_lines(made: Draft) -> list[str]:
    """Der Goldstandard als jsonl; er liegt neben den Dokumenten, nie im Baum."""
    lines = []
    for mark in made.gold:
        lines.append(
            json.dumps(
                {
                    "type": "gold",
                    "doc_id": made.doc_id,
                    "start": mark.start,
                    "end": mark.end,
                    "text": mark.text,
                    "category": mark.category,
                    "origin": mark.origin,
                    "doctype": made.doctype,
                    "format": made.fmt,
                    "language": LANGUAGE,
                    "level": "E1",
                },
                ensure_ascii=False,
            )
        )
    for mark in made.zones:
        lines.append(
            json.dumps(
                {
                    "type": "zone",
                    "doc_id": made.doc_id,
                    "start": mark.start,
                    "end": mark.end,
                    "target": mark.target,
                    "trap": mark.trap,
                },
                ensure_ascii=False,
            )
        )
    return lines


def _write_gold(outdir: Path, lines: Sequence[str]) -> None:
    target = outdir / GOLD
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")
    os.replace(temporary, target)


def _say(made: Draft, spans: int, result: str, ms: int, size: int = 0) -> None:
    print(
        f"TESTSET-DOC id={made.doc_id} format={made.fmt} doctype={made.doctype} part={made.part} "
        f"spans={spans} traps={len(made.zones)} bytes={size} ms={ms} result={result.replace(' ', '_')}",
        flush=True,
    )


def occupancy(rows: Sequence[Built]) -> dict[str, int]:
    """Die Istbesetzung je gezaehlter Zelle, in der Schreibweise des Berichts."""
    found: dict[str, int] = {}
    for row in rows:
        key = f"{row.part}/{row.format}" if row.part == "holdout" else f"{row.part}/{row.format}/{row.doctype}"
        found[key] = found.get(key, 0) + 1
    return found


def target_occupancy() -> dict[str, int]:
    """Die Sollbesetzung je gezaehlter Zelle, aus sampling.json."""
    found: dict[str, int] = {}
    for job in jobs():
        found[job.cell] = found.get(job.cell, 0) + 1
    return found


def deviations(rows: Sequence[Built]) -> tuple[str, ...]:
    """Jede Zelle, deren Ist nicht ihrem Soll entspricht, mit beiden Zahlen."""
    is_now, target = occupancy(rows), target_occupancy()
    return tuple(
        f"{key}: ist {is_now.get(key, 0)}, soll {target.get(key, 0)}"
        for key in sorted(set(is_now) | set(target))
        if is_now.get(key, 0) != target.get(key, 0)
    )


def write_manifest(rows: Sequence[Built], outdir: Path) -> None:
    """Das Manifest im Baum: Zahlen, Hashes und die Rechtslage, nie ein Gold-Wert."""
    body = {
        "about": (
            "Der deutsche Teil des Testsatzes von Plan 04-09. Die Dateien selbst liegen ausserhalb "
            "des Baums, hier stehen nur sha256, Groesse, Schicht, Quelle, Rechtslage und die ZAHL "
            "der Gold-Spannen je Kategorie und je Namensherkunft. Kein Gold-Wert steht in dieser Datei."
        ),
        "language": LANGUAGE,
        "outdir_env": OUTDIR_ENV,
        "documents": len(rows),
        "gold_spans": sum(row.gold_spans for row in rows),
        "files": [_row(row) for row in rows],
    }
    temporary = MANIFEST.with_name(MANIFEST.name + ".tmp")
    temporary.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, MANIFEST)
    print(f"TESTSET-MANIFEST files={len(rows)} outdir={outdir.name}", flush=True)


def _row(row: Built) -> dict[str, Any]:
    return {
        "name": row.name,
        "doc_id": row.doc_id,
        "sha256": row.sha256,
        "bytes": row.bytes,
        "part": row.part,
        "language": row.language,
        "format": row.format,
        "doctype": row.doctype,
        "source_id": row.source_id,
        "structure_source": row.structure_source,
        "derivative_may_be_published": row.derivative_may_be_published,
        "verbatim_share": row.verbatim_share,
        "personal_data": row.personal_data,
        "public": row.public,
        "gold_spans": row.gold_spans,
        "gold_counts": row.gold_counts,
        "origin_counts": row.origin_counts,
        "trap_counts": row.trap_counts,
        "attempts": row.attempts,
    }


def outside_repository(outdir: Path) -> Path:
    """outdir, oder Refused, wenn ein bearbeitetes Dokument in den Baum geriete (T-04-24)."""
    resolved = outdir.resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise Refused("eine Ablage im Baum wird abgewiesen, der Testsatz geht nie ins Repo")
    return resolved


def main(argv: Sequence[str]) -> int:
    if len(argv) > 1:
        sys.stderr.write("usage: python -I ci/corpus/build_testset.py [outdir]\n")
        return 2
    named = argv[0] if argv else os.environ.get(OUTDIR_ENV)
    started = time.monotonic()
    try:
        outdir = outside_repository(Path(named) if named else DEFAULT_OUTDIR)
        corpus = Path(os.environ.get(CORPUS_ENV) or DEFAULT_CORPUS)
        outdir.mkdir(parents=True, exist_ok=True)
        rows, discarded, lines = build(outdir, corpus)
        spans = sum(row.gold_spans for row in rows)
        print(
            f"TESTSET-TOTAL documents={len(rows)} discarded={len(discarded)} spans={spans} "
            f"zones={lines - spans} lines={lines} ms={int((time.monotonic() - started) * 1000)}",
            flush=True,
        )
        missed = deviations(rows)
        if missed:
            sys.stderr.write("die Sollbesetzung wurde nicht gehalten:\n" + "\n".join(missed) + "\n")
            return 2
        write_manifest(rows, outdir)
    except Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"der Lauf brach ab ({type(error).__name__})\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
