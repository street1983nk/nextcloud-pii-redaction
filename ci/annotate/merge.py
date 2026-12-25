"""Die Zusammenfuehrung der zwei Fremdmodelle: Gold-Kandidaten, Widersprueche, Guetemass (Plan 04-17).

**Die Auszeichnungen dienen ausschliesslich der Messung.** Sie sind die GEGENPROBE
gegen vergessene Spannen und nie die Quelle des Goldstandards: das Konstruktionsgold
aus Muster 10 bleibt die Hauptquelle, und das Schweigen beider Modelle loescht keine
einzige Gold-Spanne. Die Antworten werden nie als Trainingsdaten aufgehoben, nicht
hier, nicht in einem Datensatz, nicht in einem Modellordner; der Laufordner liegt
ausserhalb dieses Baums (ask_models.py) und traegt nur Rohantworten fuer die
Nachpruefbarkeit.

**Was dazu NICHT belegt ist, und zwar ausdruecklich:** D-04-05 nennt "gepruefte
Nutzungsbedingungen beider Anbieter". In dieser Phase liegt dafuer kein Beleg: die
Bedingungsseiten der beiden Anbieter wurden in Plan 04-17 **nicht gelesen**, und die
Quellenliste der Recherche fuehrt nur Preis- und Modellseiten. Die Regel oben gilt
deshalb als Hausregel dieses Projekts und nicht als Wiedergabe fremder Bedingungen.
Wer sie als Rechtsaussage braucht, liest die Bedingungen vor dem ersten echten
Aufruf und zitiert sie mit Abrufdatum (Plan 04-19 beziehungsweise 04-20) -- so wie
Plan 04-05 es fuer jede Dokumentquelle gemacht hat.

**Was zusammengefuehrt wird.** Je Stelle (Dokument, Anfang, Ende):

    beide Modelle, gleiche Kategorie, nicht im Gold  -> Gold-Kandidat fuer den Owner
    beide Modelle, gleiche Kategorie, schon im Gold  -> bestaetigt, kein Kandidat
    beide Modelle, gleiche Kategorie, Gold-Wert      -> bestaetigt, kein Kandidat
    nur ein Modell                                  -> Zeile in der Konfliktliste
    beide Modelle, verschiedene Kategorien          -> Zeile in der Konfliktliste
    nur das Gold, kein Modell                       -> bleibt Gold

Bestaetigt heisst UEBERLAPPUNG derselben Kategorie, nicht Gleichheit der Grenzen:
ein Modell, das "Frau Anna Beispiel" nennt, wo das Gold "Anna Beispiel" fuehrt,
bestaetigt dieselbe Stelle und erfindet keine zweite.
"Gold-Wert" heisst: dieselbe Zeichenkette in derselben Kategorie und demselben
Dokument steht als Eintrag im Gold, nur an anderer Stelle, etwa die Kopfzeile auf
der zweiten Seite (Plan 04-20). Sie beruehrt keine Gold-Stelle, gold_only zaehlt
also weiter Eintraege und nicht Wiederholungen.

**Das Guetemass und warum eine hohe Zahl schlecht sein kann.** Die
Uebereinstimmungsrate je Kategorie ist das Guetemass des Goldstandards selbst:
agreed durch named. Zwei Modelle derselben Generation teilen aber ihre Schwaechen
(Pitfall 4), und dann ist eine Rate nahe 100 Prozent in einer schwierigen Kategorie
kein Guetesiegel, sondern ein Warnzeichen -- beide haben dasselbe uebersehen, und
auffaellig ist das nur an den Gold-Spannen, die keiner von beiden genannt hat.
DIFFICULT_CATEGORIES fuehrt die Kategorien, die der Spike als schwierig GEMESSEN hat,
mit genau dieser Zahl, und eine Rate darueber traegt einen Warnhinweis.

**Das Gold muss in den Koordinaten des Lesertexts stehen** (Owner 24.12.2026). Die
Offsets des Konstruktionsgolds gehoeren zum Text des Erzeugers, nicht zum gelesenen
Text; gold_in_text() verortet jeden Eintrag mit dem Abgleich aus ci/eval/match.py
an hoechstens einer Stelle neu, bevor merge() ihn mit den Nennungen vergleicht.

**Zwei Ausgaben, und nur eine davon darf in ein Lauf-Log.** log_lines() und
log_report() tragen Zahlen, Zellenzaehlungen und Kategorienamen, sonst nichts: kein
Spannentext, kein linker Kontext, keine Dokumentkennung (T-04-21, dieselbe Regel wie
der Aggregat-Massstab des Tresors). owner_template() traegt den vollen Wortlaut und
bleibt lokal; sie geht nie in ein Log, einen Artefaktanhang oder eine Antwortdatei.

Standardbibliothek, kein Produktimport, keine Dokumentbibliothek, keine Datei, kein
Netz: reine Rechnung ueber das, was ask_models.py liefert.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

#: Die Kategorien, die der Spike als schwierig GEMESSEN hat, mit der Zahl dazu.
#: Eine Uebereinstimmung nahe 100 Prozent ist hier ein Warnzeichen (Pitfall 4).
DIFFICULT_CATEGORIES: Final = {
    "PERSON": "Initialen 22 von 30, also 73 Prozent",
    "DATE_OF_BIRTH": "Geburtsdaten ohne Kontextwort 13 von 86",
}
#: Ab dieser Rate traegt eine schwierige Kategorie den Warnhinweis.
WARN_RATE: Final = 0.95
#: Unter so vielen Nennungen traegt eine Zelle keinen belastbaren Wert (wie ci/eval/metrics.py).
MIN_NAMED: Final = 30
TOO_FEW: Final = "zu_wenig"
ENOUGH: Final = "belastbar"

ONE_MODEL: Final = "one_model"
CATEGORY_DIFFERS: Final = "category_differs"


@dataclass(frozen=True, slots=True)
class Candidate:
    """Eine Stelle, auf die sich beide Modelle einig sind, mit beiden Belegen."""

    doc_id: str
    start: int
    end: int
    category: str
    text: str
    left_context: str
    models: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Conflict:
    """Eine Stelle, die der Owner entscheiden muss; eine Zeile seiner Liste."""

    doc_id: str
    start: int
    end: int
    category: str
    text: str
    left_context: str
    models: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class Agreement:
    """Das Guetemass einer Kategorie: wie oft beide dasselbe sagten."""

    category: str
    named: int
    agreed: int
    rate: float
    state: str


@dataclass(frozen=True, slots=True)
class Merged:
    """Das Ergebnis einer Zusammenfuehrung."""

    candidates: tuple[Candidate, ...]
    confirmed: tuple[Candidate, ...]
    conflicts: tuple[Conflict, ...]
    gold_only: tuple[tuple[str, int, int, str], ...]
    agreement: dict[str, Agreement]
    warnings: tuple[str, ...]


def _place(entry: Mapping[str, Any]) -> tuple[str, int, int]:
    return (str(entry["doc_id"]), int(entry["start"]), int(entry["end"]))


def _overlaps(first: tuple[str, int, int], second: tuple[str, int, int]) -> bool:
    """Zwei Stellen desselben Dokuments, die sich beruehren: ein Zeichen genuegt."""
    return first[0] == second[0] and first[1] < second[2] and second[1] < first[2]


def _by_place(
    by_model: Mapping[str, Sequence[Mapping[str, Any]]],
) -> dict[tuple[str, int, int], dict[str, Mapping[str, Any]]]:
    """Jede genannte Stelle mit den Modellen, die sie genannt haben."""
    found: dict[tuple[str, int, int], dict[str, Mapping[str, Any]]] = {}
    for model, entries in by_model.items():
        for entry in entries:
            found.setdefault(_place(entry), {})[model] = entry
    return found


def agreement_of(
    by_model: Mapping[str, Sequence[Mapping[str, Any]]],
) -> dict[str, Agreement]:
    """Die Uebereinstimmungsrate je Kategorie: einig durch genannt."""
    models = sorted(by_model)
    named: dict[str, set[tuple[str, int, int]]] = {}
    agreed: dict[str, set[tuple[str, int, int]]] = {}
    for place, said in _by_place(by_model).items():
        for model in models:
            if model not in said:
                continue
            category = str(said[model]["category"])
            named.setdefault(category, set()).add(place)
            if all(other in said and str(said[other]["category"]) == category for other in models):
                agreed.setdefault(category, set()).add(place)
    found: dict[str, Agreement] = {}
    for category in sorted(named):
        count = len(named[category])
        same = len(agreed.get(category, set()))
        found[category] = Agreement(
            category=category,
            named=count,
            agreed=same,
            rate=round(same / count, 4) if count else 0.0,
            state=ENOUGH if count >= MIN_NAMED else TOO_FEW,
        )
    return found


def warnings_of(agreement: Mapping[str, Agreement]) -> tuple[str, ...]:
    """Der Warnhinweis fuer jede schwierige Kategorie nahe voller Uebereinstimmung."""
    made: list[str] = []
    for category, measured in sorted(agreement.items()):
        if category not in DIFFICULT_CATEGORIES or measured.rate < WARN_RATE:
            continue
        made.append(
            f"Kategorie {category}: Uebereinstimmung {measured.rate * 100:.1f} Prozent bei "
            f"{measured.named} Nennungen ({measured.state}). Der Spike hat genau diese Kategorie "
            f"als schwierig gemessen ({DIFFICULT_CATEGORIES[category]}); eine Rate nahe 100 Prozent "
            "ist hier ein Warnzeichen und kein Guetesiegel, weil zwei Modelle derselben Generation "
            "dieselbe Luecke teilen koennen (Pitfall 4). Pruefe die Gold-Spannen, die keines der "
            "beiden Modelle genannt hat."
        )
    return tuple(made)


def _standalone(text: str, start: int, end: int) -> bool:
    """Ein Vorkommen steht fuer sich: kein Buchstabe und keine Ziffer klebt davor oder danach."""
    before = text[start - 1] if start > 0 else " "
    after = text[end] if end < len(text) else " "
    return not before.isalnum() and not after.isalnum()


def _touches(first: tuple[int, int], second: tuple[int, int]) -> bool:
    return first[0] < second[1] and second[0] < first[1]


def place_document(
    text: str, entries: Sequence[Mapping[str, Any]], find: Callable[[str, str], Sequence[Any]]
) -> dict[int, tuple[int, int]]:
    """Je Gold-Eintrag eines Dokuments hoechstens EINE Stelle im Lesertext (Index -> Stelle).

    Kandidaten sind die allein stehenden Vorkommen seines Werts. Vergeben wird Schritt fuer
    Schritt, und eine vergebene Stelle ist fuer jeden anderen Eintrag gesperrt, auch fuer
    jedes Vorkommen, das in ihr steckt ("Beispiel" in "Anna Beispiel", die 3 in 20395):

    1. Hat ein Eintrag nur noch eine freie Stelle, bekommt er sie.
    2. Sonst ist der Eintrag dran, der im Erzeugertext am naechsten an einem schon
       verorteten Eintrag steht. Seine erwartete Stelle ist die des Nachbarn plus derselbe
       Abstand wie im Erzeugertext; er bekommt die freie Stelle, die ihr am naechsten liegt.
       Ist noch nichts verortet, gilt der Textanfang beider Texte als Nachbar.
    3. Liegen zwei freie Stellen gleich nah, oder ist keine mehr frei, bleibt der Eintrag
       unverortet: lieber eine offene Zaehlung als eine geratene Stelle.

    Seit Plan 04-24 verortet auch der Erzeuger (ci/corpus/build_testset.py, reader_marks)
    seine Einsetzungen mit genau dieser Funktion, damit es ein Nachbarprinzip gibt und keine
    Kopie, die daneben altert.
    """
    order = sorted(range(len(entries)), key=lambda index: (int(entries[index]["start"]), int(entries[index]["end"])))
    candidates = {
        index: [
            (int(match.start), int(match.end))
            for match in find(text, str(entries[index]["text"]))
            if _standalone(text, int(match.start), int(match.end))
        ]
        for index in order
    }
    placed: dict[int, tuple[int, int]] = {}
    waiting = [index for index in order if candidates[index]]
    while waiting:
        free = {
            index: [spot for spot in candidates[index] if not any(_touches(spot, taken) for taken in placed.values())]
            for index in waiting
        }
        waiting = [index for index in waiting if free[index]]
        forced = [index for index in waiting if len(free[index]) == 1]
        if forced:
            placed[forced[0]] = free[forced[0]][0]
            waiting.remove(forced[0])
            continue
        if not waiting:
            break
        _, index, expected = min(_expected(entries, placed, index) for index in waiting)
        waiting.remove(index)
        spots = sorted(free[index], key=lambda spot: abs(spot[0] - expected))
        if abs(spots[0][0] - expected) < abs(spots[1][0] - expected):
            placed[index] = spots[0]
    return placed


def _expected(
    entries: Sequence[Mapping[str, Any]], placed: Mapping[int, tuple[int, int]], index: int
) -> tuple[int, int, int]:
    """(Abstand zum naechsten verorteten Nachbarn im Erzeugertext, Index, erwartete Stelle)."""
    start = int(entries[index]["start"])
    distance, expected = start, start
    for other, spot in placed.items():
        gap = abs(start - int(entries[other]["start"]))
        if gap < distance:
            distance, expected = gap, spot[0] + start - int(entries[other]["start"])
    return (distance, index, expected)


def gold_in_text(
    texts: Mapping[str, str],
    gold: Sequence[Mapping[str, Any]],
    find: Callable[[str, str], Sequence[Any]],
) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """Das Gold in die Koordinaten des Lesertexts, bevor merge() Ueberlappungen vergleicht.

    Die Offsets im Gold stehen im Text des Erzeugers, die Nennungen der Modelle im Text des
    Lesers (Befund vom 24.12.2026: docx 0 von 18, PDF 1 von 18 Offsets stimmen). merge()
    vergleicht Stellen, also muss das Gold vorher in den Lesertext. find ist der tolerante
    Abgleich der Messreihe, ci/eval/match.py find_spans, hereingereicht, damit dieses Modul
    bei der Standardbibliothek bleibt (der Owner hat max_deviations=0 entschieden).

    **Ein Eintrag, eine Stelle** (Plan 04-20, Owner 24.12.2026). Bis dahin zaehlte jedes
    Vorkommen eines Werts als Gold-Stelle, und Lauf 2 machte aus 2.160 Eintraegen 2.695
    Stellen: eine Hausnummer "3" traf jede 3 im Text, ein Familienname jede Stelle in seinem
    vollen Namen. Jetzt bekommt jeder Eintrag hoechstens eine Stelle (place_document). Die
    Offsets des Erzeugers sind dabei nicht als Stelle gebraucht, sondern als Abstand: wie weit
    ein Eintrag von seinen Nachbarn steht, bleibt im Lesertext fast gleich, auch wenn der
    Leser ganze Bloecke verschiebt. Das gilt fuer jede Kategorie gleich und braucht kein Feld,
    das gold.jsonl nicht schon traegt. Gemessen an den 280 Dokumenten des Entwicklungsteils
    (5.040 Eintraege, max_deviations=0): 4.840 Stellen, je Eintrag eine, und 200 unverortet,
    davon 199 Werte, die der Lesertext gar nicht traegt; vorher 6.322 Stellen, davon 1.004
    Hausnummern fuer 280 Eintraege. 279 Hausnummern stehen jetzt jede direkt neben ihrer
    Strasse (Gegenprobe ueber die Vorlage, nicht ueber diesen Abgleich), die 280. ist
    unverortet statt in einer IBAN: die OCR las "40" als "AO".

    Ein Wert, den der Lesertext nicht traegt, oder ein Eintrag, dessen Stellen alle schon
    vergeben sind, wird gezaehlt (Dokument, Kategorie) und nie an eine erfundene Stelle
    gelegt. Weitere Vorkommen eines Gold-Werts, etwa eine Kopfzeile auf jeder Seite, sind
    damit keine Gold-STELLEN mehr; merge() erkennt sie trotzdem als bekannten Wert.

    **Zeilen der Form 2** (Plan 04-24). Eine Goldzeile mit coords "reader" hat der Erzeuger
    schon im Lesertext verortet, samt jeder Folgestelle (Kopfzeile je Seite). Sie wird hier
    nicht neu verortet, sondern nur exakt nachgeprueft: steht ihr read nicht Zeichen fuer
    Zeichen an start:end des Lesertexts, wird sie als unverortet gezaehlt und nie an eine
    andere Stelle geschoben. Eine Zeile mit coords "source" hat schon der Erzeuger nicht
    verortet und wird ebenso gezaehlt. Zeilen ohne coords (Form 1) gehen den Weg von oben,
    damit die eingefrorenen Zahlen aus 04-20 reproduzierbar bleiben.
    """
    by_doc: dict[str, list[Mapping[str, Any]]] = {}
    for entry in gold:
        by_doc.setdefault(str(entry["doc_id"]), []).append(entry)
    placed: list[dict[str, Any]] = []
    unlocatable: list[tuple[str, str]] = []
    for doc_id, entries in by_doc.items():
        text = texts.get(doc_id)
        legacy = [entry for entry in entries if "coords" not in entry]
        spots = place_document(text, legacy, find) if text is not None and legacy else {}
        for index, entry in enumerate(legacy):
            category = str(entry["category"])
            if index not in spots:
                unlocatable.append((doc_id, category))
                continue
            start, end = spots[index]
            placed.append(
                {"doc_id": doc_id, "start": start, "end": end, "text": str(entry["text"]), "category": category}
            )
        for entry in entries:
            if "coords" not in entry:
                continue
            category = str(entry["category"])
            start, end = int(entry["start"]), int(entry["end"])
            read = str(entry.get("read", ""))
            if entry["coords"] != "reader" or text is None or not read or text[start:end] != read:
                unlocatable.append((doc_id, category))
                continue
            placed.append(
                {
                    "doc_id": doc_id,
                    "start": start,
                    "end": end,
                    "text": str(entry["text"]),
                    "read": read,
                    "category": category,
                }
            )
    placed.sort(key=lambda entry: (entry["doc_id"], entry["start"], entry["end"], entry["category"]))
    return (placed, sorted(unlocatable))


def merge(
    by_model: Mapping[str, Sequence[Mapping[str, Any]]],
    gold: Sequence[Mapping[str, Any]],
) -> Merged:
    """Beide Modelle gegen das Konstruktionsgold halten; das Gold bleibt die Hauptquelle."""
    models = sorted(by_model)
    gold_places = [(_place(entry), str(entry["category"])) for entry in gold]
    gold_values = {(str(entry["doc_id"]), str(entry["category"]), str(entry.get("text", ""))) for entry in gold}
    candidates: list[Candidate] = []
    confirmed: list[Candidate] = []
    conflicts: list[Conflict] = []
    touched: set[tuple[str, int, int]] = set()

    for place, said in sorted(_by_place(by_model).items()):
        naming = sorted(said)
        categories = {str(said[model]["category"]) for model in naming}
        first = said[naming[0]]
        shared = str(first["category"])
        row = {
            "doc_id": place[0],
            "start": place[1],
            "end": place[2],
            "text": str(first["text"]),
            "left_context": str(first["left_context"]),
        }
        if len(naming) < len(models) or len(categories) > 1:
            conflicts.append(
                Conflict(
                    **row,
                    category=shared if len(categories) == 1 else "|".join(sorted(categories)),
                    models=tuple(naming),
                    reason=ONE_MODEL if len(naming) < len(models) else CATEGORY_DIFFERS,
                )
            )
            continue
        known = [spot for spot, category in gold_places if category == shared and _overlaps(spot, place)]
        touched.update(known)
        found = Candidate(**row, category=shared, models=tuple(naming))
        # Eine weitere Stelle eines Gold-Werts (Kopfzeile je Seite) ist bekannt, kein Kandidat;
        # die Gold-Stelle selbst beruehrt sie nicht, gold_only zaehlt weiter nach Eintraegen.
        same_value = (place[0], shared, row["text"]) in gold_values
        (confirmed if known or same_value else candidates).append(found)

    missed = tuple((spot[0], spot[1], spot[2], category) for spot, category in gold_places if spot not in touched)
    agreement = agreement_of(by_model)
    return Merged(
        candidates=tuple(candidates),
        confirmed=tuple(confirmed),
        conflicts=tuple(conflicts),
        gold_only=missed,
        agreement=agreement,
        warnings=warnings_of(agreement),
    )


def log_report(held: Merged) -> dict[str, Any]:
    """Die Aggregatfassung fuer das Lauf-Log: Zahlen und Kategorienamen, sonst nichts."""
    return {
        "candidates": len(held.candidates),
        "confirmed": len(held.confirmed),
        "conflicts": len(held.conflicts),
        "gold_only": len(held.gold_only),
        "by_category": {
            category: {
                "named": measured.named,
                "agreed": measured.agreed,
                "rate": measured.rate,
                "state": measured.state,
            }
            for category, measured in sorted(held.agreement.items())
        },
        "warnings": list(held.warnings),
    }


def log_lines(held: Merged) -> list[str]:
    """Dieselben Zahlen als Zeilen, in der Schreibweise der uebrigen Lauf-Logs."""
    made = [
        f"ANNOTATE-MERGE category={measured.category} named={measured.named} "
        f"agreed={measured.agreed} rate={measured.rate:.4f} state={measured.state}"
        for _, measured in sorted(held.agreement.items())
    ]
    made.append(
        f"ANNOTATE-MERGE-TOTAL candidates={len(held.candidates)} confirmed={len(held.confirmed)} "
        f"conflicts={len(held.conflicts)} gold_only={len(held.gold_only)}"
    )
    made += [f"ANNOTATE-MERGE-WARN {line}" for line in held.warnings]
    return made


def owner_template(held: Merged) -> dict[str, Any]:
    """Die vollstaendige Vorlage fuer den Owner. Sie bleibt lokal und geht in kein Log."""
    return {
        "about": (
            "Entscheidungsvorlage des Fremdmodell-Laufs (Plan 04-17). Sie traegt den Wortlaut "
            "der Holdout-Spannen und bleibt deshalb lokal: nie in ein Lauf-Log, nie in ein "
            "Artefakt, nie in eine Antwortdatei."
        ),
        "candidates": [
            {
                "doc_id": found.doc_id,
                "start": found.start,
                "end": found.end,
                "category": found.category,
                "text": found.text,
                "left_context": found.left_context,
                "models": list(found.models),
            }
            for found in held.candidates
        ],
        "conflicts": [
            {
                "doc_id": found.doc_id,
                "start": found.start,
                "end": found.end,
                "category": found.category,
                "text": found.text,
                "left_context": found.left_context,
                "models": list(found.models),
                "reason": found.reason,
            }
            for found in held.conflicts
        ],
        "confirmed": len(held.confirmed),
        "gold_only": [
            {"doc_id": doc_id, "start": start, "end": end, "category": category}
            for doc_id, start, end, category in held.gold_only
        ],
        "by_category": log_report(held)["by_category"],
        "warnings": list(held.warnings),
    }
