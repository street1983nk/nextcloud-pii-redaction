"""Der Fremdmodell-Lauf ueber die oeffentlichen Holdout-Dokumente (Plan 04-17).

usage: python -I ci/annotate/ask_models.py <testsetdir> <runsdir> --max-usd=<x> | --check

Dies ist die EINZIGE Stelle der ganzen Phase, an der Dokumenttext diesen Rechner
verlaesst. Entsprechend eng ist sie gebaut:

**Zwei Modelle, zwei Hosts, kein Hersteller-SDK.** gemini-3.1-pro-preview und
gpt-6.1-sol (Owner-Entscheid 07.11.2026), angesprochen mit urllib aus der
Standardbibliothek. Ein SDK wuerde den Anfragekoerper mit jeder Version
unbemerkt aendern; hier steht er in body() und sonst nirgends. Jedes Netzziel,
Weiterleitungen eingeschlossen, muss https auf Port 443 und auf der Allowlist
sein.

**Das Tor vor dem Versand.** Je Datei liest der Lauf ihre Zeile aus
ci/corpus/local_manifest.json und verlangt: Zeile vorhanden, public true,
personal_data in {none, officials_only}, sha256 der Datei gleich dem
Manifestwert. Ein FEHLENDES Feld ist ein Abbruch und gilt nie als none. Eine
Datei ohne Manifestzeile wird nie versandt.

**Warum das Tor public nachrechnet, statt es zu glauben.** In allen 380 Zeilen
des Manifests steht public auf true, aber nicht wegen der Lizenz: in 144 Zeilen
steht derivative_may_be_published auf false (gemessen am 22.12.2026), und ihre
Oeffentlichkeit haengt allein am gemessenen verbatim_share von 0,0. Steigt der in
einem spaeteren Lauf, kippen genau diese Zeilen. Ein Tor, das nur das
gespeicherte Flag liest, behauptete also eine Rechtsaussage, die es nicht prueft.
public_by_the_rule() rechnet die Regel aus Plan 04-09 aus ihren drei Eingaengen
nach, und das Tor verlangt, dass Flag und Nachrechnung uebereinstimmen.

**Oeffentlich heisst nicht personenbezugsfrei** (Pitfall 5 der Recherche):
Paragraf 5 UrhG regelt das Urheberrecht, nicht den Datenschutz. Deshalb steht
personal_data als eigene Bedingung neben public und nicht hinter ihr.

**Abschneiden ist ein Fehlschlag, nie ein kurzes Ergebnis** (gleiche Regel wie
DET-09). Drei Pruefungen, jede fuer sich ausreichend: ein Stueck ueber der
Zeichengrenze geht gar nicht erst hinaus, eine Antwort, die nicht als JSON
aufgeht, bricht den Lauf ab, und finish_reason ungleich dem Erfolgswert oder
truncated true ebenfalls.

**Reproduzierbar ueber das Artefakt, nicht ueber den erneuten Aufruf.** seed ist
bei Gemini ausdruecklich "best effort", und ein Vorschaumodell kann
zurueckgezogen werden (AR-04-05). Der Lauf schreibt deshalb request.json,
prompt.v1.txt, je Antwort eine Datei und SHA256SUMS; replay() liest diesen
Ordner und liefert dieselben Spannen, ganz ohne Netz.

**Eine bezahlte Antwort geht nie verloren** (Plan 04-20, Fix A, Owner 24.12.2026).
Der Ordner steht vor dem ersten Aufruf, und jede Antwort liegt darin, sobald sie
da ist. Bricht der Lauf ab, schliesst er den Teilordner mit request.json,
failure.json (Modell, Aufruf, Fehlertyp, HTTP-Status, nie ein Text) und
SHA256SUMS, und der Abbruch bleibt ein Fehlschlag mit Exit 2.

**Erst die Schluessel pruefen, dann bezahlen** (Fix B): check_keys() fragt je
Anbieter per GET das konfigurierte Modell ab, den Schluessel im Kopf. Ein
abgewiesener Schluessel oder ein fehlendes Modell ist eine Abweisung, bevor der
Laeufer von Plan 04-20 den Tresor oeffnet.

**Der Ordner liegt nie im Repository.** Modellantworten als Datensatz aufzuheben
ist das Anti-Pattern von Muster 9; ein Laufordner innerhalb dieses Baums wird
abgewiesen, bevor ein Aufruf hinausgeht. Plan 04-20 haelt nur seinen Hash fest.

**Schluessel.** Nur aus der Umgebung, nie in ein Log, nie in ein Artefakt. WO sie
liegen, ist nicht entschieden: das ist die offene Owner-Frage aus Plan 04-19.
Ohne Schluessel bricht der Lauf ab und sagt genau das.

Zeilen im Lauf-Log (nie ein Dokumenttext, nie ein Spannenwert):

    ANNOTATE-COST model=<name> documents=<n> input_tokens=<n> output_tokens=<n> usd=<x>
    ANNOTATE-COST-TOTAL usd=<x>
    ANNOTATE-GATE path=<pfad> result=ok
    ANNOTATE-CALL model=<name> doc=<id> chunk=<n> request_bytes=<n> response_bytes=<n>
    ANNOTATE-TOTAL documents=<n> calls=<n> spans=<n> contradictions=<n> ms=<n>
    ANNOTATE-FAILED model=<name> call=<n> error=<typ> http_status=<n|None>
    ANNOTATE-KEY-CHECK model=<name> result=ok

Exit 2 fuer falsche Argumente, ein fehlendes Verzeichnis, ein geschlossenes Tor,
ein fremdes Netzziel, einen fehlenden Schluessel oder einen abgeschnittenen Lauf.
Sonst 0. Standardbibliothek, kein Produktimport, keine Dokumentbibliothek.
"""

import hashlib
import html
import http.client
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parents[1]
PROMPT: Final = HERE / "prompts" / "holdout.v1.txt"
PROMPT_NAME: Final = "prompt.v1.txt"
SCHEMA: Final = HERE / "schema.json"
LOCAL_MANIFEST: Final = HERE.parent / "corpus" / "local_manifest.json"
#: Wo die Dokumente liegen; derselbe Schalter wie im Erzeuger.
OUTDIR_ENV: Final = "PII_TESTSET_DIR"
DOCUMENTS: Final = "documents"
#: Nur dieser Teil des Testsatzes geht hinaus; der Entwicklungsteil nie.
PART: Final = "holdout"
SUMS: Final = "SHA256SUMS"
REQUEST: Final = "request.json"
#: Die Fehlerdatei eines gescheiterten Laufs (Plan 04-20, Fix A): Modell, Aufruf, Fehlertyp,
#: HTTP-Status. Nie ein Schluessel, nie ein Antworttext, nie eine Fehlermeldung des Anbieters.
FAILURE: Final = "failure.json"
TIMEOUT_S: Final = 300
#: Die Zeitgrenze des Gueltigkeitsabrufs vor dem Oeffnen; er traegt keinen Dokumenttext.
CHECK_TIMEOUT_S: Final = 30
CHUNK_BYTES: Final = 1 << 20

#: Die Felder, die das Tor je Zeile liest. Ein fehlendes ist ein Abbruch.
GATE_FIELDS: Final = (
    "public",
    "personal_data",
    "derivative_may_be_published",
    "verbatim_share",
    "sha256",
    "source_id",
)
#: personal_data, das hinausgehen darf. Alles andere, auch ein unbekannter Wert, nicht.
HARMLESS: Final = ("none", "officials_only")

#: Wie viele Zeichen linken Kontext der Prompt verlangt; mehr wird auf die letzten gekuerzt.
CONTEXT_CHARS: Final = 20
#: Hoechstlaenge eines Stuecks. 24.000 Zeichen sind rund 6.000 Token und damit weit
#: unter jedem Kontextfenster der beiden Modelle; die Grenze begrenzt die Antwort,
#: nicht das Fenster.
CHUNK_CHARS: Final = 24_000
#: Die laengste Form, die eine Kategorie dieses Testsatzes annehmen kann: eine IBAN
#: hat nach ISO 13616 hoechstens 34 Zeichen. Das ist eine Schranke aus der
#: Kategorienliste, keine Messung am Goldstandard (der liegt nicht im Repository).
LONGEST_VALUE_CHARS: Final = 34
#: Die Ueberlappung zweier Stuecke. Sie muss jede Spanne samt ihrem Kontext an einer
#: Stueckgrenze ganz in das naechste Stueck tragen, also mehr als
#: LONGEST_VALUE_CHARS + CONTEXT_CHARS; 400 ist das Siebenfache davon.
OVERLAP_CHARS: Final = 400

#: Zeichen je Token, die Faustzahl der Recherche. Eine Schaetzung, und als solche
#: benannt: gemessen wird der Zeichenumfang, nicht der Tokenumfang.
CHARS_PER_TOKEN: Final = 4
#: Ausgabe-Token je Dokument, aus der Rechnung der Recherche uebernommen (Muster 9).
#: Ebenfalls eine Annahme; die Eingabeseite dagegen ist gerechnet. Die Zahl meint die
#: sichtbare Antwort. Beide Anbieter rechnen die Denk-Token zur Ausgabe, die Kosten
#: liegen also darueber, um wie viel, ist ungemessen (04-API-FORM.md).
OUTPUT_TOKENS_PER_DOCUMENT: Final = 2_000
PER_MILLION: Final = 1_000_000

#: Die Denkstufe von gemini-3.1-pro-preview (Weg C, Owner 24.12.2026). Gelesen am 24.12.2026:
#: Leitfaden https://ai.google.dev/gemini-api/docs/thinking#thinking-levels, Tabellenzeile
#: "gemini-3.1-pro-preview | On (high) | low, medium, high"; Referenz
#: https://ai.google.dev/api/generate-content, GenerationConfig.thinkingConfig.thinkingLevel,
#: "Possible values: ... MINIMAL ... LOW ... MEDIUM ... HIGH ... XHIGH". MINIMAL kennt dieses
#: Modell nicht, LOW ist die niedrigste zulaessige Stufe. GPT bleibt bei seiner Vorgabe.
THINKING_LEVEL: Final = "LOW"
#: Hoechstens so viele Ausgabe-Token je Aufruf, Denk-Token eingeschlossen (OpenAI:
#: max_output_tokens "including visible output tokens and reasoning tokens"; Gemini:
#: maxOutputTokens, laut Leitfaden "including thought tokens"). Auf dieser Grenze steht die
#: vorsichtige Obergrenze der Kostenbremse. Lauf 1 brauchte bei Gemini im Mittel rund
#: 13.000, bei GPT rund 3.200 Ausgabe-Token je Aufruf; 32.768 laesst beiden Luft.
MAX_OUTPUT_TOKENS: Final = 32_768
#: Kein Deckel eines Holdout-Laufs darf hoeher liegen (Owner 24.12.2026: hoechstens 30 $ fuer
#: die ganze Fremdmodell-Messung: 11,22 $ Lauf 1, hoechstens 1,20 $ Probe, hoechstens 17,50 $).
MAX_USD_CEILING: Final = 17.5
#: Aufschlag auf jede gerechnete Summe: die OpenAI-Abrechnung lag nach Lauf 1 rund 3 Prozent
#: ueber der Rechnung aus usage (Hauptsitzung 24.12.2026); 5 Prozent halten die Bremse sicher.
COST_MARGIN: Final = 1.05
#: Die Endung des Namens einer Antwort, die eine Wiederholung ist.
RETRY_MARK: Final = "retry"
_FINISH_WORD: Final = re.compile(r"\A[A-Za-z_]{1,32}\Z")

#: Die Sprache des Dokuments, wie der Prompt sie nennt.
LANGUAGE_NAMES: Final = {"de": "Deutsch", "en": "Englisch", "fr": "Französisch"}
LANGUAGE_MARK: Final = "{language}"

_TAG: Final = re.compile(r"<[^>]+>")


class Refused(Exception):
    """Ein Grund, nichts (mehr) hinauszuschicken."""


class RunFailed(Refused):
    """Eine Antwort, die abgeschnitten ist: der Lauf gilt als fehlgeschlagen."""


class TruncatedEmpty(RunFailed):
    """truncated true und keine einzige Nennung: diese Anfrage darf genau einmal wiederholt werden."""


class CostCap(RunFailed):
    """Der naechste Aufruf koennte den Deckel reissen, oder eine Antwort hat ihn schon gerissen."""


class TransferFailed(RunFailed):
    """Die Uebertragung brach ab (http.client: IncompleteRead, BadStatusLine und Verwandte).

    Befund der ersten echten Probe vom 24.12.2026: der Router schloss nach rund 38 Sekunden und
    143 Bytes. cause traegt den Typ der Ursache fuer failure.json; partial den Rest, den nur
    die lokale Probe als Diagnose ablegt, nie der Holdout-Lauf und nie ein Log.
    """

    def __init__(self, message: str, cause: str, partial: bytes) -> None:
        super().__init__(message)
        self.cause = cause
        self.partial = partial


@dataclass(frozen=True, slots=True)
class Model:
    """Ein Fremdmodell mit allem, was seinen Aufruf festlegt."""

    name: str
    kind: str
    host: str
    url: str
    key_var: str
    key_header: str
    key_prefix: str
    #: Dollar je einer Million Token, Eingabe und Ausgabe.
    price_in: float
    price_out: float
    #: Der Wert, der eine vollstaendige Antwort bedeutet.
    success: str
    #: Der Gueltigkeitsabruf vor dem Oeffnen (Plan 04-20, Fix B): GET auf genau dieses Modell.
    check_url: str
    #: Die Denkstufe, wenn der Koerper eine setzt; None heisst die Vorgabe des Anbieters.
    thinking_level: str | None = None
    #: Der Modellname im Koerper, wenn er nicht in einen Dateinamen passt (Hugging Face).
    api_name: str = ""


#: Die beiden Modelle, festgeschrieben (Owner 07.11.2026). Die Preise stehen in der
#: Recherche: gpt-6.1-sol 2 $ / 10 $ aus der Preistabelle des Anbieters (HIGH).
#: gemini-3.1-pro-preview 2 $ / 12 $ stand am 17.12.2026 nur bei Aggregatoren und ist
#: seit dem 22.12.2026 aus der Preisseite des Anbieters belegt (Anfragen bis 200.000
#: Token, 04-API-FORM.md). Bei beiden zaehlen die Denk-Token zur Ausgabe.
MODELS: Final = (
    Model(
        name="gemini-3.1-pro-preview",
        kind="gemini",
        host="generativelanguage.googleapis.com",
        url=("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-pro-preview:generateContent"),
        key_var="PII_ANNOTATE_GEMINI_KEY",
        key_header="x-goog-api-key",
        key_prefix="",
        price_in=2.0,
        price_out=12.0,
        success="STOP",
        check_url="https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-pro-preview",
        thinking_level=THINKING_LEVEL,
    ),
    Model(
        name="gpt-6.1-sol",
        kind="openai",
        host="api.openai.com",
        url="https://api.openai.com/v1/responses",
        key_var="PII_ANNOTATE_OPENAI_KEY",
        key_header="Authorization",
        key_prefix="Bearer ",
        price_in=2.0,
        price_out=10.0,
        success="completed",
        check_url="https://api.openai.com/v1/models/gpt-6.1-sol",
    ),
)
ALLOWED_HOSTS: Final = frozenset(model.host for model in MODELS)

#: Mistral Large 4 ueber den Hugging-Face-Router, nur fuer die lokale Probe und nicht in
#: MODELS: ob es ein Modell des Holdout-Laufs wird, entscheidet der Owner nach der Probe, und
#: die Nutzungsbedingungen prueft die Hauptsitzung vorher. Gelesen am 24.12.2026: routing.md
#: "...:novita | Only Novita, or an error if it doesn't serve the model" und "A pinned provider
#: (`:novita`) is never replaced"; providers.md "### Mistral `:mistral`". Preis aus der
#: Router-Liste /v1/models vom 24.12.2026 (Anbieter mistral: input 0.7, output 2.1 je 1M),
#: hier als Konstante und nie aus dem Netz gelesen. Der Gueltigkeitsabruf ist whoami-v2 der
#: Hugging-Face-API; er kennt kein Modell, prueft also nur den Schluessel.
MISTRAL: Final = Model(
    name="mistral-large-4-1t-a52b",
    kind="chat",
    host="router.huggingface.co",
    url="https://router.huggingface.co/v1/chat/completions",
    key_var="PII_ANNOTATE_HF_KEY",
    key_header="Authorization",
    key_prefix="Bearer ",
    price_in=0.7,
    price_out=2.1,
    success="stop",
    check_url="https://huggingface.co/api/whoami-v2",
    api_name="mistralai/Mistral-Large-4-1T-A52B:mistral",
)


@dataclass(frozen=True, slots=True)
class Span:
    """Ein Vorkommen, das ein Modell genannt und die lokale Suche wiedergefunden hat."""

    doc_id: str
    model: str
    start: int
    end: int
    text: str
    category: str


@dataclass(frozen=True, slots=True)
class Contradiction:
    """Eine Nennung, die sich lokal nicht eindeutig aufloesen laesst.

    not_found und category zaehlen nie als Treffer. ambiguous ist seit Plan 04-20 (Owner
    24.12.2026) nur noch Kennzahl: places sagt, an wie vielen Stellen die Nennung trotzdem
    als Spanne zaehlt, und lost ist wahr nur dort, wo nichts davon uebrig blieb. cause
    traegt bei not_found die Ursache (not_found_cause), sonst bleibt es leer.
    """

    doc_id: str
    model: str
    category: str
    reason: str
    left_context: str
    places: int = 0
    cause: str = ""

    @property
    def lost(self) -> bool:
        """True, wenn die Nennung an keiner Stelle als Spanne zaehlt."""
        return self.places == 0


@dataclass(frozen=True, slots=True)
class Result:
    """Was ein Lauf oder eine Wiedergabe ergeben hat."""

    documents: int
    calls: int
    spans: tuple[Span, ...]
    contradictions: tuple[Contradiction, ...]
    failed: tuple[str, ...]


# -- Prompt und Schema -----------------------------------------------------------------


def prompt_template() -> str:
    """Der unveraenderliche Prompt v1. Eine Aenderung ist holdout.v2.txt, nie eine Korrektur."""
    return PROMPT.read_text(encoding="utf-8")


def prompt_digest() -> str:
    """Der sha256 des Prompts; er steht in jedem Laufartefakt."""
    return hashlib.sha256(PROMPT.read_bytes()).hexdigest()


def prompt_for(language: str) -> str:
    """Der Prompt fuer eine Sprache: deutsch wie immer, aber er nennt die Sprache des Dokuments."""
    if language not in LANGUAGE_NAMES:
        raise Refused(f"{language} ist keine Sprache des Testsatzes {tuple(LANGUAGE_NAMES)}")
    return prompt_template().replace(LANGUAGE_MARK, LANGUAGE_NAMES[language])


def schema() -> dict[str, Any]:
    """Das Antwortschema v1, so wie es in den Anfragekoerper geht."""
    held = json.loads(SCHEMA.read_text(encoding="utf-8"))
    if not isinstance(held, dict):
        raise Refused(f"{SCHEMA.name} traegt kein Objekt")
    return held


def categories() -> tuple[str, ...]:
    """Die feste Kategorienliste, aus dem Schema gelesen und nirgends zweimal geschrieben."""
    enum = schema()["properties"]["findings"]["items"]["properties"]["category"]["enum"]
    return tuple(str(name) for name in enum)


# -- das Tor ---------------------------------------------------------------------------


def public_by_the_rule(row: Mapping[str, Any]) -> bool:
    """Die Regel aus Plan 04-09, aus ihren drei Eingaengen nachgerechnet.

    "public: true genau dann, wenn personal_data in {none, officials_only} ist UND
    entweder die Quelle derivative_may_be_published: true traegt oder der gemessene
    woertliche Anteil aus der Quelle (verbatim_share) gleich 0 ist."

    Der zweite Teil ist der, auf den es hier ankommt: fuer 144 der 380 Zeilen traegt
    allein der gemessene Anteil die Oeffentlichkeit.
    """
    harmless = str(row["personal_data"]) in HARMLESS
    allowed = bool(row["derivative_may_be_published"]) or float(row["verbatim_share"]) == 0.0
    return harmless and allowed


def gate(row: Mapping[str, Any], raw: bytes) -> None:
    """Das Tor vor dem Versand. Es laesst durch oder weist ab, nie etwas dazwischen."""
    missing = [field for field in GATE_FIELDS if field not in row]
    if missing:
        raise Refused(
            f"die Manifestzeile traegt kein {', kein '.join(missing)}; ein fehlendes Feld "
            "ist ein Abbruch und gilt nie als none"
        )
    personal = str(row["personal_data"])
    if personal not in HARMLESS:
        raise Refused(f"personal_data {personal} darf diesen Rechner nie verlassen")
    if not bool(row["public"]):
        raise Refused("public false: dieses Dokument geht an keine fremde API")
    if not public_by_the_rule(row):
        raise Refused(
            "public true widerspricht der nachgerechneten Regel aus Plan 04-09: "
            f"derivative_may_be_published={row['derivative_may_be_published']} und "
            f"verbatim_share={row['verbatim_share']} tragen sie nicht"
        )
    found = hashlib.sha256(raw).hexdigest()
    if found != str(row["sha256"]):
        raise Refused("die Datei ist nicht die, deren sha256 im Manifest steht")


def rows_by_path(held: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Das Manifest nach Pfad, so wie das Tor es nachschlaegt."""
    return {str(row["path"]): dict(row) for row in held["files"]}


# -- Netzziele -------------------------------------------------------------------------


def host_of(url: str) -> str:
    """Nur der Host, klein geschrieben; ein Pfad gehoert nie in eine Fehlermeldung."""
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return "?"


def hosts_of(model: Model) -> frozenset[str]:
    """Die Hosts, die ein Modell erreichen darf: sein Aufruf und sein Gueltigkeitsabruf."""
    return frozenset({model.host, host_of(model.check_url)})


def host_allowed(url: str, hosts: frozenset[str] = ALLOWED_HOSTS) -> bool:
    """https, Port 443, kein Benutzerteil, und genau einer der erlaubten Hosts (sonst die zwei API-Hosts)."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.username is not None or parts.password is not None:
        return False
    try:
        port = parts.port
    except ValueError:
        return False
    if port not in {None, 443}:
        return False
    return (parts.hostname or "").lower() in hosts


class AllowlistRedirects(urllib.request.HTTPRedirectHandler):
    """Folgt einer Weiterleitung nur zu einem Ziel, das host_allowed annimmt."""

    def __init__(self, hosts: frozenset[str] = ALLOWED_HOSTS) -> None:
        super().__init__()
        self.hosts = hosts

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        if not host_allowed(newurl, self.hosts):
            raise Refused(f"Weiterleitung auf den Host {host_of(newurl)}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def default_opener(hosts: frozenset[str] = ALLOWED_HOSTS) -> Any:
    return urllib.request.build_opener(AllowlistRedirects(hosts))


# -- Stueckelung -----------------------------------------------------------------------


def chunks(text: str) -> list[tuple[int, str]]:
    """Der Text in Stuecken mit Ueberlappung, je Stueck seine Anfangsstelle im Ganzen."""
    if len(text) <= CHUNK_CHARS:
        return [(0, text)]
    step = CHUNK_CHARS - OVERLAP_CHARS
    made: list[tuple[int, str]] = []
    start = 0
    while start < len(text):
        made.append((start, text[start : start + CHUNK_CHARS]))
        if start + CHUNK_CHARS >= len(text):
            break
        start += step
    return made


# -- der Anfragekoerper ------------------------------------------------------------------


def body(model: Model, prompt: str, chunk: str) -> dict[str, Any]:
    """Der Koerper einer Anfrage: Schema, Speicherverbot und der Prompt mit dem Text.

    Die Form ist am 22.12.2026 gegen die Unterlagen beider Anbieter gelesen worden
    (04-API-FORM.md im Phasenordner), nicht gegen eine echte Antwort gemessen. Was
    daraus folgt und warum es so dasteht:

    - Kein Stichprobenparameter. gpt-6.1-sol nimmt temperature nicht an, und fuer
      Gemini 3 sagt der Anbieter, sie aus jeder Anfrage zu entfernen. Die
      Wiederholbarkeit hing nie daran: sie kommt aus dem eingefrorenen Artefakt.
    - Gemini bekommt das Schema ueber responseFormat.text. responseSchema ist
      abgekuendigt und kennt zwei Schluessel unseres Schemas nicht; candidateCount
      wird von Gemini 3 nicht unterstuetzt und war ohnehin die Vorgabe.
    - Das Modell steht bei Gemini in der Adresse und nicht im Koerper, so wie in
      den REST-Beispielen des Anbieters.
    - "store": false bei beiden. Ohne das Feld speichern beide Schnittstellen die
      Anfrage (04-TERMS.md Abschnitt 2), und das ist nicht, was D-04-05 zusagt.
    - Weg C (Owner 24.12.2026): Gemini denkt auf der Stufe seines Modells
      (THINKING_LEVEL), beide haben MAX_OUTPUT_TOKENS als Ausgabegrenze, die die
      Kostenbremse traegt. GPT bekommt keinen reasoning-Parameter und denkt wie bisher.
    """
    if len(chunk) > CHUNK_CHARS:
        raise Refused(f"ein Stueck von {len(chunk)} Zeichen ueber der Grenze von {CHUNK_CHARS} Zeichen")
    asked = f"{prompt}\n{chunk}"
    if model.kind == "gemini":
        config: dict[str, Any] = {
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
            "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema()}},
        }
        if model.thinking_level is not None:
            config["thinkingConfig"] = {"thinkingLevel": model.thinking_level}
        return {
            "contents": [{"parts": [{"text": asked}], "role": "user"}],
            "generationConfig": config,
            "store": False,
        }
    if model.kind == "chat":
        # chat-completion.md: response_format "Possible values: json_schema"; die Router-Liste
        # nennt fuer Mistral Large 4 supports_structured_output true und max_tokens.
        return {
            "max_tokens": MAX_OUTPUT_TOKENS,
            "messages": [{"content": asked, "role": "user"}],
            "model": model.api_name or model.name,
            "response_format": {
                "json_schema": {"name": "pii_holdout_annotation_v1", "schema": schema(), "strict": True},
                "type": "json_schema",
            },
        }
    return {
        "input": [{"content": [{"text": asked, "type": "input_text"}], "role": "user"}],
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "model": model.name,
        "store": False,
        "text": {
            "format": {
                "name": "pii_holdout_annotation_v1",
                "schema": schema(),
                "strict": True,
                "type": "json_schema",
            }
        },
    }


def body_bytes(model: Model, prompt: str, chunk: str) -> bytes:
    """Derselbe Koerper als Bytes, byteweise reproduzierbar: feste Reihenfolge, feste Trenner."""
    return json.dumps(body(model, prompt, chunk), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


# -- die Antwort -------------------------------------------------------------------------


def answer_of(model: Model, raw: Mapping[str, Any]) -> dict[str, Any]:
    """Die Nutzlast einer Rohantwort, oder RunFailed.

    Die Form beider Antworten ist aus den Anbieterunterlagen uebernommen, am
    22.12.2026 dort nachgelesen (04-API-FORM.md) und NICHT gegen eine echte Antwort
    gemessen; ohne Schluessel geht kein Aufruf hinaus (Plan 04-19). Faellt sie anders
    aus, faellt dieser Leser auf, nicht still durch.
    """
    if model.kind == "gemini":
        candidates = list(raw.get("candidates") or [])
        if not candidates:
            raise RunFailed(f"{model.name} antwortete ohne candidates")
        finish = str(candidates[0].get("finishReason", ""))
        pieces = [str(part.get("text", "")) for part in candidates[0].get("content", {}).get("parts") or []]
    elif model.kind == "chat":
        choices = list(raw.get("choices") or [])
        if not choices:
            raise RunFailed(f"{model.name} antwortete ohne choices")
        finish = str(choices[0].get("finish_reason", ""))
        content = (choices[0].get("message") or {}).get("content")
        if not isinstance(content, str):
            raise RunFailed(f"{model.name} antwortete ohne Textinhalt")
        pieces = [content]
    else:
        finish = str(raw.get("status", ""))
        if raw.get("incomplete_details"):
            raise RunFailed(f"{model.name} nennt incomplete_details")
        messages = [item for item in raw.get("output") or [] if item.get("type") == "message"]
        if not messages:
            raise RunFailed(f"{model.name} antwortete ohne eine Nachricht")
        pieces = [
            str(part.get("text", "")) for part in messages[0].get("content") or [] if part.get("type") == "output_text"
        ]
    if finish != model.success:
        raise RunFailed(f"{model.name} endete mit {finish or 'ohne Angabe'} statt {model.success}")
    held = json.loads("".join(pieces))
    if not isinstance(held, dict):
        raise RunFailed(f"{model.name} antwortete nicht mit einem Objekt")
    if bool(held.get("truncated")):
        if not held.get("findings"):
            raise TruncatedEmpty(f"{model.name} meldet truncated true ohne eine einzige Nennung")
        raise RunFailed(f"{model.name} meldet truncated true: der Lauf gilt als fehlgeschlagen")
    if "findings" not in held:
        raise RunFailed(f"{model.name} antwortete ohne findings")
    return held


# -- die Kosten einer Antwort und die Bremse -------------------------------------------------


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def usage_of(model: Model, raw: Mapping[str, Any]) -> tuple[int, int, int] | None:
    """(Eingabe, Ausgabe samt Denk-Token, Denk-Token) aus der usage einer Antwort, oder None.

    Gemini (Referenz generate-content, UsageMetadata): promptTokenCount, candidatesTokenCount
    und thoughtsTokenCount ("Number of tokens of thoughts for thinking models"); bezahlt wird
    beides als Ausgabe. OpenAI (OpenAPI 2.3.0, ResponseUsage): input_tokens, output_tokens und
    output_tokens_details.reasoning_tokens, die in output_tokens schon enthalten sind.
    """
    if model.kind == "gemini":
        held = raw.get("usageMetadata")
        if not isinstance(held, Mapping):
            return None
        given, visible = _count(held.get("promptTokenCount")), _count(held.get("candidatesTokenCount", 0))
        thoughts = _count(held.get("thoughtsTokenCount", 0))
        if given is None or visible is None or thoughts is None:
            return None
        return (given, visible + thoughts, thoughts)
    held = raw.get("usage")
    if not isinstance(held, Mapping):
        return None
    if model.kind == "chat":
        # OpenAI-kompatibel: prompt_tokens, completion_tokens samt Denk-Token, wenn gemeldet
        # completion_tokens_details.reasoning_tokens (darin schon enthalten).
        details = held.get("completion_tokens_details")
        given, out = _count(held.get("prompt_tokens")), _count(held.get("completion_tokens"))
    else:
        details = held.get("output_tokens_details")
        given, out = _count(held.get("input_tokens")), _count(held.get("output_tokens"))
    thoughts = _count(details.get("reasoning_tokens", 0)) if isinstance(details, Mapping) else 0
    if given is None or out is None or thoughts is None:
        return None
    return (given, out, thoughts)


def cost_of(model: Model, usage: tuple[int, int, int]) -> float:
    """Dollar einer Antwort aus ihrer usage, mit den Preisen aus MODELS, ohne Aufschlag."""
    given, out, _ = usage
    return given / PER_MILLION * model.price_in + out / PER_MILLION * model.price_out


def bound_of(model: Model, payload: bytes) -> float:
    """Die vorsichtige Obergrenze eines Aufrufs samt Aufschlag: jedes Byte des Koerpers als ein
    Eingabe-Token (ein Token ist nie kuerzer als ein Byte) und die ganze Ausgabegrenze."""
    raw = len(payload) / PER_MILLION * model.price_in + MAX_OUTPUT_TOKENS / PER_MILLION * model.price_out
    return raw * COST_MARGIN


def cap_of(text: str, ceiling: float = MAX_USD_CEILING) -> float:
    """Der Deckel eines Laufs: eine Zahl groesser 0 und hoechstens ceiling, sonst Refused."""
    try:
        value = float(text)
    except ValueError:
        raise Refused(f"der Deckel muss eine Zahl in Dollar sein, nicht {text!r}") from None
    if not math.isfinite(value) or value <= 0 or value > ceiling:
        raise Refused(f"der Deckel muss groesser als 0 und hoechstens {ceiling:.2f} Dollar sein")
    return value


def finish_of(model: Model, raw: Mapping[str, Any]) -> str:
    """finishReason oder status einer Antwort fuer das Log, nur wenn er ein kurzes Wort ist."""
    if model.kind == "gemini":
        candidates = raw.get("candidates")
        first = candidates[0] if isinstance(candidates, list) and candidates else {}
        found = first.get("finishReason", "") if isinstance(first, Mapping) else ""
    elif model.kind == "chat":
        choices = raw.get("choices")
        first = choices[0] if isinstance(choices, list) and choices else {}
        found = first.get("finish_reason", "") if isinstance(first, Mapping) else ""
    else:
        found = raw.get("status", "")
    return found if isinstance(found, str) and _FINISH_WORD.match(found) else "?"


@dataclass(slots=True)
class Progress:
    """Wo der Lauf steht: Aufrufe, Ausgaben samt Aufschlag, Deckel und der laufende Aufruf."""

    cap: float
    usd: float = 0.0
    calls: int = 0
    call_number: int = 0
    current: tuple[Model, str, int] | None = None
    log: list[dict[str, Any]] = field(default_factory=list)


# -- die lokale Suche ----------------------------------------------------------------------


def locate(text: str, value: str, context: str) -> list[int]:
    """Jede Stelle, an der value woertlich steht und der linke Kontext dazu passt."""
    tail = context[-CONTEXT_CHARS:]
    found: list[int] = []
    start = text.find(value)
    while start >= 0:
        if text[:start].endswith(tail):
            found.append(start)
        start = text.find(value, start + 1)
    return found


def at_chunk_starts(text: str, places: Sequence[int], context: str) -> list[int]:
    """Die Stellen, an denen ein KURZER Kontext echt ist: direkt am Anfang eines Stuecks.

    Der Prompt verlangt 20 Zeichen und "am Textanfang entsprechend weniger"; ein Modell sieht
    nur sein Stueck, also ist ein kuerzerer Kontext nur dort woertlich, wo das Stueck beginnt.
    Ein voller Kontext laesst die Stellen, wie sie sind.
    """
    tail = context[-CONTEXT_CHARS:]
    if len(tail) >= CONTEXT_CHARS:
        return list(places)
    starts = {start for start, _ in chunks(text)}
    return [place for place in places if place - len(tail) in starts]


#: Die Ursachen eines not_found, nur als Kennzahl; die Suche selbst bleibt exakt.
CAUSE_ABSENT: Final = "absent"
CAUSE_SPACING: Final = "spacing"
CAUSE_CONTEXT_EDGE: Final = "context_edge"
CAUSE_CONTEXT: Final = "context"
#: Der nahe Teil des Kontexts, direkt vor dem Wert. Gemessen an den Probeantworten vom
#: 24.12.2026 (drei Entwicklungsdokumente, vier Arme, 7 not_found): viermal stimmten die
#: letzten 17 bis 19 Zeichen und nur der ferne Rand nicht, dreimal stimmte der Kontext gar
#: nicht (1, 1 und 7 gleiche Zeichen am Ende). Die Haelfte trennt beide Gruppen. Kein
#: einziges not_found der Probe lag am Leerraum des Werts.
NEAR_CHARS: Final = CONTEXT_CHARS // 2
#: Was zwischen Modellwert und Lesertext nur Satz ist: Leerraum aller Art, Bindestrich, weiches Trennzeichen.
_SPACING: Final = re.compile(r"[\s\-\u00ad]+")


def not_found_cause(text: str, value: str, context: str) -> str:
    """Warum eine Nennung nicht gefunden wurde, als Wort fuer die Zaehlung; nie eine Stelle.

    absent: der Wert steht nicht im Text, auch nicht mit anderem Leerraum. spacing: er steht
    da, sobald Leerraum, Zeilenumbruch und Bindestrich keine Rolle spielen. context_edge: er
    steht woertlich da, und die NEAR_CHARS Zeichen vor ihm stimmen, nur der ferne Rand des
    Kontexts nicht. context: er steht da, aber der Kontext passt an keiner Stelle.
    """
    if not value:
        return CAUSE_ABSENT
    if value in text:
        near = context[-CONTEXT_CHARS:][-NEAR_CHARS:]
        found = text.find(value)
        while found >= 0:
            if text[:found].endswith(near):
                return CAUSE_CONTEXT_EDGE
            found = text.find(value, found + 1)
        return CAUSE_CONTEXT
    squeezed = _SPACING.sub("", value)
    return CAUSE_SPACING if squeezed and squeezed in _SPACING.sub("", text) else CAUSE_ABSENT


def spans_of(
    doc_id: str, model: str, text: str, findings: Sequence[Mapping[str, Any]]
) -> tuple[list[Span], list[Contradiction]]:
    """Die Nennungen eines Modells als Spannen im Dokument, plus alles, was offen bleibt.

    Die Position bestimmt diese Funktion lokal durch exakte Suche; eine Zeichenkette,
    die nicht dasteht, zaehlt als Widerspruch und nie als Treffer. Dieselbe Spanne
    aus zwei Stuecken faellt ueber ihre Stelle im GANZEN Text zusammen und wird
    einmal gezaehlt, nicht zweimal.

    **Wiederholte Werte** (Plan 04-20, Owner 24.12.2026). Steht derselbe Wert mit demselben
    Kontext an mehreren Stellen, etwa eine Kopfzeile auf jeder Seite, dann zaehlt die
    Nennung an JEDER dieser Stellen: der Kontext kann sie nicht trennen, und fuer die
    Schwaerzung ist jedes Vorkommen PII. Vorher fiel sie ganz weg (Lauf 2: PERSON ambiguous
    488 bei Gemini, 474 bei GPT). Der Widerspruch ambiguous bleibt als Kennzahl stehen und
    traegt die Zahl der Stellen. Zwei Grenzen gegen erfundene Stellen: ein kurzer Kontext
    waehlt zuerst die Stellen am Stueckanfang (at_chunk_starts), und ein LEERER Kontext
    verteilt nie, denn er passt vor jedem Vorkommen, auch vor jeder 3 im Text.
    """
    allowed = set(categories())
    spans: dict[tuple[int, int, str], Span] = {}
    wrong: list[Contradiction] = []
    for finding in findings:
        value = str(finding.get("text", ""))
        category = str(finding.get("category", ""))
        context = str(finding.get("left_context", ""))
        if category not in allowed:
            wrong.append(Contradiction(doc_id, model, category, "category", context))
            continue
        places = locate(text, value, context) if value else []
        if not places:
            cause = not_found_cause(text, value, context)
            wrong.append(Contradiction(doc_id, model, category, "not_found", context, cause=cause))
            continue
        if len(places) > 1:
            places = at_chunk_starts(text, places, context) or places
        if len(places) > 1:
            places = places if context[-CONTEXT_CHARS:] else []
            wrong.append(Contradiction(doc_id, model, category, "ambiguous", context, places=len(places)))
        for start in places:
            key = (start, start + len(value), category)
            spans.setdefault(key, Span(doc_id, model, start, start + len(value), value, category))
    return ([spans[key] for key in sorted(spans)], wrong)


# -- die Kosten ----------------------------------------------------------------------------


def estimate(chunk_chars: Sequence[int], documents: int) -> dict[str, dict[str, float]]:
    """Token und Dollar je Modell, aus dem echten Zeichenumfang gerechnet.

    Die Eingabeseite ist gerechnet: jedes Stueck, das wirklich hinausgeht, mit seinen
    Zeichen. Die Ausgabeseite ist eine Annahme aus der Recherche
    (OUTPUT_TOKENS_PER_DOCUMENT) und steht hier als solche, weil sie sich ohne einen
    echten Lauf nicht messen laesst.
    """
    input_tokens = sum(math.ceil(count / CHARS_PER_TOKEN) for count in chunk_chars)
    output_tokens = documents * OUTPUT_TOKENS_PER_DOCUMENT
    found: dict[str, dict[str, float]] = {}
    for model in MODELS:
        usd = input_tokens / PER_MILLION * model.price_in + output_tokens / PER_MILLION * model.price_out
        found[model.name] = {
            "input_tokens": float(input_tokens),
            "output_tokens": float(output_tokens),
            "usd": round(usd, 4),
        }
    found["total"] = {
        "input_tokens": float(input_tokens * len(MODELS)),
        "output_tokens": float(output_tokens * len(MODELS)),
        "usd": round(sum(found[model.name]["usd"] for model in MODELS), 4),
    }
    return found


def cost_lines(held: Mapping[str, Mapping[str, float]], documents: int) -> list[str]:
    """Die Zeilen, die vor dem ersten Aufruf im Log stehen."""
    made = [
        f"ANNOTATE-COST model={model.name} documents={documents} "
        f"input_tokens={int(held[model.name]['input_tokens'])} "
        f"output_tokens={int(held[model.name]['output_tokens'])} usd={held[model.name]['usd']:.2f}"
        for model in MODELS
    ]
    made.append(f"ANNOTATE-COST-TOTAL usd={held['total']['usd']:.2f}")
    return made


# -- die Artefakte ---------------------------------------------------------------------------


def digest_of(path: Path) -> str:
    running = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(CHUNK_BYTES):
            running.update(block)
    return running.hexdigest()


def sums_text(folder: Path) -> str:
    """SHA256SUMS ueber jede Datei des Laufordners ausser sich selbst, in fester Reihenfolge."""
    names = sorted(path.name for path in folder.iterdir() if path.is_file() and path.name != SUMS)
    return "".join(f"{digest_of(folder / name)}  {name}\n" for name in names)


def verify_sums(folder: Path) -> list[str]:
    """Jede Datei, die nicht mehr die ist, die SHA256SUMS nennt; dazu jede, die fehlt oder zuviel ist."""
    target = folder / SUMS
    if not target.is_file():
        return [SUMS]
    held: dict[str, str] = {}
    for line in target.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        if name:
            held[name] = digest
    found = {path.name: digest_of(path) for path in folder.iterdir() if path.is_file() and path.name != SUMS}
    return sorted(set(held) ^ set(found) | {name for name in held if held[name] != found.get(name)})


def response_name(model: Model, doc_id: str, number: int, retry: bool = False) -> str:
    """response.<modell>.<dok>.<nr>.json, eine Wiederholung mit .retry vor .json.

    Muster 9 nennt eine Antwort je Dokument. Mit Stueckelung sind es mehrere, also
    traegt der Name die Nummer des Stuecks; so bleibt eine Rohantwort eine Datei.
    """
    tail = f".{RETRY_MARK}" if retry else ""
    return f"response.{model.name}.{doc_id}.{number:02d}{tail}.json"


def write_text(path: Path, text: str) -> None:
    """Text schreiben, immer mit Zeilenende \\n: write_text schriebe auf Windows CRLF."""
    path.write_text(text, encoding="utf-8", newline="\n")


# -- die Dokumente ----------------------------------------------------------------------------


def office_text(path: Path) -> str:
    """Der Text eines odt oder docx, mit zipfile und einer Auszeichnungswaesche gelesen.

    Standardbibliothek und bewusst grob, wie die Positivkontrolle des Erzeugers: er
    liest eher zu viel als zu wenig, und zu viel macht die woertliche Suche nur
    strenger.
    """
    pieces: list[str] = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".xml") or name.startswith(("_rels", "docProps")):
                continue
            raw = archive.read(name).decode("utf-8", errors="replace")
            pieces.append(html.unescape(_TAG.sub(" ", raw)))
    return "\n".join(pieces)


def document_text(path: Path) -> str:
    """Der Text eines Dokuments, ohne jede Dokumentbibliothek des Produkts.

    docx und odt liest diese Datei selbst. Fuer PDF gibt es in der
    Standardbibliothek keinen Leser; ci/pdf_text.py ist einer, und Plan 04-20 reicht
    ihn als reader herein. Geraten wird hier nichts.
    """
    if path.suffix in (".docx", ".odt"):
        return office_text(path)
    if path.suffix == ".txt":
        return path.read_text(encoding="utf-8")
    raise Refused(f"fuer {path.suffix} bringt dieses Modul keinen Leser mit; Plan 04-20 reicht einen herein")


# -- der Lauf ------------------------------------------------------------------------------------


def keys_of(env: Mapping[str, str]) -> dict[str, str]:
    """Die Schluessel aus der Umgebung; ohne sie geht nichts hinaus."""
    found = {model.name: env.get(model.key_var, "").strip() for model in MODELS}
    missing = [model.key_var for model in MODELS if not found[model.name]]
    if missing:
        raise Refused(
            f"ohne {' und ohne '.join(missing)} geht kein Aufruf hinaus. Wo die Schluessel "
            "liegen, ist nicht entschieden: das ist die offene Owner-Frage aus Plan 04-19 "
            "(Geheimnis einer Umgebung mit Pflichtfreigabe oder Schluessel nur lokal)."
        )
    return found


def inside_repository(folder: Path) -> bool:
    """Liegt der Laufordner in diesem Baum? Dann nicht: Antworten sind kein Datensatz."""
    try:
        folder.resolve().relative_to(REPO_ROOT)
    except ValueError:
        return False
    return True


def ask_once(model: Model, key: str, payload: bytes, opener: Any) -> bytes:
    """Ein Aufruf. Der Schluessel steht im Kopf und nirgends sonst."""
    if not host_allowed(model.url, hosts_of(model)):
        raise Refused(f"das Ziel von {model.name} ist nicht auf der Allowlist ({host_of(model.url)})")
    request = urllib.request.Request(  # noqa: S310 - host_allowed prueft Schema, Port und Host davor
        model.url,
        data=payload,
        headers={"Content-Type": "application/json", model.key_header: f"{model.key_prefix}{key}"},
        method="POST",
    )
    try:
        with opener.open(request, timeout=TIMEOUT_S) as answer:
            if not host_allowed(answer.geturl(), hosts_of(model)):
                raise Refused(f"die Antwort kam von {host_of(answer.geturl())}")
            return answer.read()
    except http.client.HTTPException as error:
        partial = getattr(error, "partial", b"")
        raise TransferFailed(
            f"die Uebertragung von {model.name} brach ab ({type(error).__name__})",
            type(error).__name__,
            partial if isinstance(partial, bytes) else b"",
        ) from None


def check_access(model: Model, key: str, opener: Any) -> None:
    """Der Gueltigkeitsabruf eines Anbieters: GET auf genau das konfigurierte Modell (Plan 04-20, Fix B).

    Ein Abruf der Modellbeschreibung traegt keinen Dokumenttext und erzeugt keine Ausgabe;
    dass er nichts kostet, ist eine Annahme aus den Preisseiten beider Anbieter, die nur
    Token abrechnen (04-API-FORM.md), nicht gemessen. Abgerufen wird das eine Modell und
    nicht die ganze Liste: die Liste bei Gemini ist seitenweise, ein Modell auf einer
    spaeteren Seite saehe sonst aus wie ein fehlendes. Der Schluessel steht im Kopf, wie
    beim bezahlten Aufruf; bei Gemini also in x-goog-api-key und nie als Abfrageparameter.
    """
    if not host_allowed(model.check_url, hosts_of(model)):
        raise Refused(f"der Abruf von {model.name} ist nicht auf der Allowlist ({host_of(model.check_url)})")
    request = urllib.request.Request(  # noqa: S310 - host_allowed prueft Schema, Port und Host davor
        model.check_url,
        headers={model.key_header: f"{model.key_prefix}{key}"},
        method="GET",
    )
    try:
        with opener.open(request, timeout=CHECK_TIMEOUT_S) as answer:
            if not host_allowed(answer.geturl(), hosts_of(model)):
                raise Refused(f"der Abruf von {model.name} kam von {host_of(answer.geturl())}")
            held = json.loads(answer.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        # Weder der Koerper der Fehlerantwort noch ihre Meldung gehen weiter: nur der Status.
        status = int(error.code)
        error.close()
        if status == 404:
            raise Refused(f"{model.name} fehlt fuer diesen Schluessel (HTTP 404); {model.key_var} pruefen") from None
        raise Refused(f"der Schluessel in {model.key_var} wird abgewiesen (HTTP {status})") from None
    except (urllib.error.URLError, OSError, http.client.HTTPException) as error:
        raise Refused(f"{model.host} ist nicht erreichbar ({type(error).__name__})") from None
    except ValueError:
        raise Refused(f"der Abruf von {model.name} antwortete nicht mit JSON") from None
    if model.kind == "chat":
        # whoami-v2 nennt den Konto-Namen; er wird geprueft, nie ausgegeben.
        if not isinstance(held, dict) or not isinstance(held.get("name"), str) or not held["name"]:
            raise Refused(f"der Schluessel in {model.key_var} ergibt kein Konto")
        return
    expected = f"models/{model.name}" if model.kind == "gemini" else model.name
    named = (held.get("name") if model.kind == "gemini" else held.get("id")) if isinstance(held, dict) else None
    if named != expected:
        raise Refused(f"{model.name} fehlt in der Antwort des Anbieters; {model.key_var} pruefen")


def check_keys(keys: Mapping[str, str], opener: Any) -> None:
    """Beide Schluessel gueltig und beide Modelle erreichbar, oder Refused; nacheinander, je Anbieter einzeln."""
    for model in MODELS:
        check_access(model, keys[model.name], opener)
        print(f"ANNOTATE-KEY-CHECK model={model.name} result=ok", flush=True)


def failure_record(progress: Progress, error: BaseException) -> dict[str, Any]:
    """Was die Fehlerdatei traegt: wer, wann, welcher Typ, welcher Status, wieviel. Kein Text.

    progress.current ist der Aufruf, der lief oder verweigert wurde (Modell, Dokument, Stueck);
    None, wenn der Lauf vor dem ersten Aufruf scheiterte. Die Meldung der Ausnahme steht nie
    darin: sie koennte aus der Antwort des Anbieters stammen. Betrag und Deckel sind Zahlen.
    """
    status = int(error.code) if isinstance(error, urllib.error.HTTPError) else None
    current = progress.current
    return {
        "failed": True,
        "model": current[0].name if current else None,
        "call": progress.call_number,
        "doc_id": current[1] if current else None,
        "chunk": current[2] if current else None,
        "error": str(getattr(error, "cause", type(error).__name__)),
        "http_status": status,
        "usd_spent": round(progress.usd, 6),
        "usd_cap": progress.cap,
    }


def selected(held: Mapping[str, Any], outdir: Path) -> list[dict[str, Any]]:
    """Die Holdout-Zeilen des Manifests; eine Datei ohne Zeile bricht den Lauf ab."""
    folder = outdir / DOCUMENTS
    if not folder.is_dir():
        raise Refused(f"{folder} liegt nicht; setze {OUTDIR_ENV} oder nenne das Verzeichnis als Argument")
    known = rows_by_path(held)
    stray = sorted(
        f"{DOCUMENTS}/{path.name}"
        for path in folder.iterdir()
        if path.is_file() and f"{DOCUMENTS}/{path.name}" not in known
    )
    if stray:
        raise Refused(f"{len(stray)} Datei(en) ohne Manifestzeile im Verzeichnis, zuerst {stray[0]}")
    return [row for row in known.values() if str(row["part"]) == PART]


def run_once(
    outdir: Path,
    runs: Path,
    opener: Any,
    reader: Callable[[Path], str],
    env: Mapping[str, str],
    check_only: bool = False,
    max_usd: float | None = None,
) -> Result:
    """Ein ganzer Lauf: Tor, Kostenanzeige, Aufrufe, Artefakte."""
    if not check_only and max_usd is None:
        raise Refused("ohne Deckel (--max-usd) geht kein Aufruf hinaus")
    held = json.loads(LOCAL_MANIFEST.read_text(encoding="utf-8"))
    rows = selected(held, outdir)
    if not rows:
        raise Refused(f"das Manifest nennt keine Zeile mit part {PART}")
    foreign = [model.name for model in MODELS if not host_allowed(model.url)]
    if foreign:
        raise Refused(f"das Ziel von {', '.join(foreign)} ist nicht auf der Allowlist der zwei API-Hosts")
    keys = {} if check_only else keys_of(env)
    if not check_only and inside_repository(runs):
        raise Refused(f"{runs} liegt in diesem Baum; Modellantworten werden nie als Datensatz aufgehoben")

    texts: dict[str, str] = {}
    pieces: dict[str, list[tuple[int, str]]] = {}
    for row in sorted(rows, key=lambda entry: str(entry["path"])):
        path = outdir / str(row["path"])
        gate(row, path.read_bytes())
        print(f"ANNOTATE-GATE path={row['path']} result=ok", flush=True)
        texts[str(row["doc_id"])] = reader(path)
        pieces[str(row["doc_id"])] = chunks(texts[str(row["doc_id"])])
    if check_only:
        return Result(len(rows), 0, (), (), ())

    lengths = [
        len(prompt_for(str(row["language"]))) + len(piece) + 1
        for row in rows
        for _, piece in pieces[str(row["doc_id"])]
    ]
    for line in cost_lines(estimate(lengths, len(rows)), len(rows)):
        print(line, flush=True)

    started = time.monotonic()
    cap = cap_of(str(max_usd))
    _folder, spans, wrong, progress = run_rows(rows, texts, pieces, keys, opener, runs, cap)
    print(
        f"ANNOTATE-TOTAL documents={len(rows)} calls={progress.calls} spans={len(spans)} "
        f"contradictions={len(wrong)} usd={progress.usd:.6f} ms={int((time.monotonic() - started) * 1000)}",
        flush=True,
    )
    return Result(len(rows), progress.calls, tuple(spans), tuple(wrong), ())


def answered(
    model: Model,
    key: str,
    payload: bytes,
    opener: Any,
    folder: Path,
    place: tuple[str, int],
    progress: Progress,
    asked: list[dict[str, Any]],
    retry_of: str | None = None,
) -> dict[str, Any]:
    """Ein bezahlter Aufruf mit Bremse davor, Ablage sofort danach, Kosten und Logzeile.

    Vor dem Aufruf: reisst bisher plus Obergrenze den Deckel, geht er nicht hinaus (CostCap).
    Nach der Antwort: sie liegt im Ordner und in request.json, bevor sie gelesen wird; ihre
    Kosten kommen aus usage, fehlt die, zaehlt die Obergrenze. Reisst eine Antwort den Deckel
    trotz Obergrenze, endet der Lauf sofort.
    """
    doc_id, number = place
    progress.current = (model, doc_id, number)
    progress.call_number = progress.calls + 1
    bound = bound_of(model, payload)
    if progress.usd + bound > progress.cap:
        raise CostCap(f"bisher {progress.usd:.4f} $ und hoechstens {bound:.4f} $ fuer den naechsten Aufruf")
    progress.calls += 1
    started = time.monotonic()
    raw = ask_once(model, key, payload, opener)
    ms = int((time.monotonic() - started) * 1000)
    name = response_name(model, doc_id, number, retry=retry_of is not None)
    (folder / name).write_bytes(raw)
    entry: dict[str, Any] = {
        "model": model.name,
        "chunk": number,
        "body_sha256": hashlib.sha256(payload).hexdigest(),
        "response_file": name,
    }
    if retry_of is not None:
        entry["retry_of"] = retry_of
    asked.append(entry)
    try:
        held: Any = json.loads(raw.decode("utf-8"))
    except ValueError:
        held = None
    usage = usage_of(model, held) if isinstance(held, Mapping) else None
    usd = cost_of(model, usage) * COST_MARGIN if usage is not None else bound
    progress.usd += usd
    given, out, thoughts = usage if usage is not None else (0, 0, 0)
    finish = finish_of(model, held) if isinstance(held, Mapping) else "?"
    progress.log.append(
        {
            "model": model.name,
            "doc_id": doc_id,
            "chunk": number,
            "finish": finish,
            "input_tokens": given,
            "output_tokens": out,
            "thoughts_tokens": thoughts,
            "usd": round(usd, 6),
            "total_usd": round(progress.usd, 6),
            "ms": ms,
            "retry": retry_of is not None,
        }
    )
    print(
        f"ANNOTATE-CALL model={model.name} doc={doc_id} chunk={number} request_bytes={len(payload)} "
        f"response_bytes={len(raw)} finish={finish} in={given} out={out} thoughts={thoughts} "
        f"usd={usd:.6f} total_usd={progress.usd:.6f} ms={ms}",
        flush=True,
    )
    if progress.usd > progress.cap:
        raise CostCap(f"die Antwort hat den Deckel gerissen: {progress.usd:.4f} $")
    if held is None:
        raise RunFailed(f"{model.name} antwortete nicht mit JSON")
    return answer_of(model, held)


def ask_rows(
    rows: Sequence[Mapping[str, Any]],
    texts: Mapping[str, str],
    pieces: Mapping[str, list[tuple[int, str]]],
    keys: Mapping[str, str],
    opener: Any,
    folder: Path,
    progress: Progress,
    record: list[dict[str, Any]],
    models: Sequence[Model] = MODELS,
) -> tuple[list[Span], list[Contradiction]]:
    """Jedes Dokument an jedes Modell, Stueck fuer Stueck; record waechst mit, auch beim Abbruch.

    truncated true ohne eine einzige Nennung (Lauf 1, Aufruf 113) wird genau einmal wiederholt;
    beide Antworten bleiben im Ordner, die erste traegt superseded_by. Kommt die Wiederholung
    wieder abgeschnitten zurueck, scheitert der Lauf. truncated mit Nennungen scheitert sofort.
    """
    spans: list[Span] = []
    wrong: list[Contradiction] = []
    for row in sorted(rows, key=lambda entry: str(entry["path"])):
        doc_id = str(row["doc_id"])
        prompt = prompt_for(str(row["language"]))
        asked: list[dict[str, Any]] = []
        record.append(
            {
                "doc_id": doc_id,
                "path": str(row["path"]),
                "sha256": str(row["sha256"]),
                "language": str(row["language"]),
                "chunks": len(pieces[doc_id]),
                "requests": asked,
            }
        )
        for model in models:
            for number, (_, piece) in enumerate(pieces[doc_id], start=1):
                payload = body_bytes(model, prompt, piece)
                place = (doc_id, number)
                try:
                    held = answered(model, keys[model.name], payload, opener, folder, place, progress, asked)
                except TruncatedEmpty:
                    first = asked[-1]["response_file"]
                    asked[-1]["superseded_by"] = response_name(model, doc_id, number, retry=True)
                    print(f"ANNOTATE-RETRY model={model.name} doc={doc_id} chunk={number}", flush=True)
                    held = answered(
                        model, keys[model.name], payload, opener, folder, place, progress, asked, retry_of=first
                    )
                made, open_ends = spans_of(doc_id, model.name, texts[doc_id], held["findings"])
                spans += made
                wrong += open_ends
    return (spans, wrong)


def run_rows(
    rows: Sequence[Mapping[str, Any]],
    texts: Mapping[str, str],
    pieces: Mapping[str, list[tuple[int, str]]],
    keys: Mapping[str, str],
    opener: Any,
    runs: Path,
    cap: float,
    models: Sequence[Model] = MODELS,
    progress: Progress | None = None,
) -> tuple[Path, list[Span], list[Contradiction], Progress]:
    """Ein Laufordner ueber rows: angelegt vor dem ersten Aufruf, geschlossen auch beim Abbruch.

    Plan 04-20, Fix A: bricht der Lauf bei Aufruf N ab, sind die bezahlten Antworten 1 bis
    N-1 vollstaendig, die gescheiterte N-te liegt dabei, wenn sie ankam, und failure.json
    sagt, woran. Ein Fehlschlag bleibt ein Fehlschlag: die Ausnahme geht weiter.
    """
    folder = start_run(runs)
    progress = Progress(cap=cap) if progress is None else progress
    record: list[dict[str, Any]] = []
    try:
        spans, wrong = ask_rows(rows, texts, pieces, keys, opener, folder, progress, record, models)
    except Exception as error:
        # Breit gefangen, damit jeder Abbruch den Ordner schliesst; weitergereicht wird er unveraendert.
        failure = failure_record(progress, error)
        finish_run(folder, record, cap, failure, models)
        print(
            f"ANNOTATE-FAILED model={failure['model']} call={failure['call']} error={failure['error']} "
            f"http_status={failure['http_status']} usd={progress.usd:.6f}",
            flush=True,
        )
        raise
    finish_run(folder, record, cap, None, models)
    return (folder, spans, wrong, progress)


def request_record(
    documents: Sequence[Mapping[str, Any]], max_usd: float, models: Sequence[Model] = MODELS
) -> dict[str, Any]:
    """request.json: Modelle, Parameter, der sha256 des Prompts und einer je Dokument.

    Kein Zeitstempel: zwei Laeufe ueber denselben Satz schreiben dieselben Bytes, und
    genau das macht den Lauf nachpruefbar. Das Datum traegt der Ordnername.
    """
    return {
        "about": (
            "Der Fremdmodell-Lauf von Plan 04-17. Reproduzierbar ueber dieses Artefakt, "
            "nicht ueber den erneuten Aufruf."
        ),
        "plan": "04-17",
        "prompt_file": PROMPT_NAME,
        "prompt_sha256": prompt_digest(),
        "schema_sha256": hashlib.sha256(SCHEMA.read_bytes()).hexdigest(),
        "chunk_chars": CHUNK_CHARS,
        "overlap_chars": OVERLAP_CHARS,
        "models": [
            {
                "name": model.name,
                "url": model.url,
                "store": False,
                "key_header": model.key_header,
                "success": model.success,
                "thinking_level": model.thinking_level,
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "price_in": model.price_in,
                "price_out": model.price_out,
            }
            for model in models
        ],
        "max_usd": max_usd,
        "cost_margin": COST_MARGIN,
        "documents": list(documents),
    }


def start_run(runs: Path) -> Path:
    """Den Laufordner anlegen, mit dem Prompt darin; die Antworten kommen einzeln dazu."""
    folder = runs / time.strftime("%Y-%m-%d", time.gmtime())
    folder.mkdir(parents=True, exist_ok=True)
    write_text(folder / PROMPT_NAME, prompt_template())
    return folder


def finish_run(
    folder: Path,
    documents: Sequence[Mapping[str, Any]],
    max_usd: float,
    failure: Mapping[str, Any] | None = None,
    models: Sequence[Model] = MODELS,
) -> Path:
    """Den Laufordner schliessen: request.json, bei einem Fehlschlag die Fehlerdatei, dann SHA256SUMS darueber."""
    write_text(
        folder / REQUEST, json.dumps(request_record(documents, max_usd, models), ensure_ascii=False, indent=1) + "\n"
    )
    if failure is not None:
        write_text(folder / FAILURE, json.dumps(dict(failure), ensure_ascii=False, indent=1) + "\n")
    write_text(folder / SUMS, sums_text(folder))
    return folder


def replay(folder: Path, outdir: Path, reader: Callable[[Path], str] | None = None) -> Result:
    """Einen eingefrorenen Lauf wiedergeben: dieselben Spannen, ohne Netz.

    Zuerst SHA256SUMS, dann der sha256 jedes Dokuments gegen request.json, erst dann
    die Spannen. Die Reihenfolge gehoert dazu: ein vertauschtes Dokument faellt auf,
    bevor eine einzige Spanne gerechnet wird.
    """
    read = reader if reader is not None else document_text
    different = verify_sums(folder)
    if different:
        raise Refused(f"SHA256SUMS stimmt fuer {len(different)} Datei(en) nicht, zuerst {different[0]}")
    held = json.loads((folder / REQUEST).read_text(encoding="utf-8"))
    by_name = {model.name: model for model in MODELS}
    spans: list[Span] = []
    wrong: list[Contradiction] = []
    failed: list[str] = []
    for document in held["documents"]:
        path = outdir / str(document["path"])
        if digest_of(path) != str(document["sha256"]):
            raise Refused(f"{document['path']} ist nicht mehr die Datei, deren sha256 der Lauf nennt")
        text = read(path)
        for asked in document["requests"]:
            if asked.get("superseded_by"):
                # Die erste Antwort einer Wiederholung zaehlt nie: sie war leer und abgeschnitten.
                continue
            model = by_name[str(asked["model"])]
            raw = json.loads((folder / str(asked["response_file"])).read_text(encoding="utf-8"))
            try:
                payload = answer_of(model, raw)
            except RunFailed as broken:
                failed.append(f"{asked['response_file']}: {broken}")
                continue
            made, open_ends = spans_of(str(document["doc_id"]), model.name, text, payload["findings"])
            spans += made
            wrong += open_ends
    return Result(len(held["documents"]), 0, tuple(spans), tuple(wrong), tuple(failed))


def main(
    argv: list[str],
    opener: Any = None,
    reader: Callable[[Path], str] | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    flags = [piece for piece in argv if piece.startswith("--")]
    rest = [piece for piece in argv if not piece.startswith("--")]
    caps = [flag.split("=", 1)[1] for flag in flags if flag.startswith("--max-usd=")]
    if len(rest) != 2 or [flag for flag in flags if flag != "--check" and not flag.startswith("--max-usd=")]:
        sys.stderr.write(f"usage: python -I {Path(__file__).name} <testsetdir> <runsdir> [--check]\n")
        return 2
    try:
        run_once(
            Path(rest[0]).resolve(),
            Path(rest[1]),
            opener if opener is not None else default_opener(),
            reader if reader is not None else document_text,
            env if env is not None else os.environ,
            check_only="--check" in flags,
            max_usd=cap_of(caps[0]) if len(caps) == 1 else None,
        )
    except Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException) as error:
        sys.stderr.write(f"der Lauf brach ab ({type(error).__name__})\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
