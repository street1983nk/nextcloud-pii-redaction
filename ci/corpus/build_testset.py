"""Der Testsatz in drei Sprachen: Echtstruktur, Kunstpersonen, Gold durch Konstruktion.

usage: python -I ci/corpus/build_testset.py [outdir] [languages]

400 Dokumente ueber vier Formate und sieben Dokumenttypen: 240 deutsche (Plan
04-09), 80 englische und 80 franzoesische (Plan 04-12), 280 im Entwicklungsteil
und 120 im Holdout, die Sollbesetzung je Zelle aus ci/corpus/sampling.json
(per_language). Eine Abweichung bricht den Lauf ab und nennt die Zelle.

languages ist eine Liste wie "en,fr"; ohne Angabe baut der Lauf alle drei
Sprachen. Eine Sprache, die ein Lauf nicht baut, behaelt ihre Zeilen aus dem
vorigen Manifest und ihre Zeilen in gold.jsonl; der Hash-Test haelt sie gegen
den Ordner, stammen beide aus zwei Laeufen, wird er rot.

**Sprachrichtig statt uebersetzt (Plan 04-12).** Ein englisches Dokument traegt
eine National Insurance Number und eine IBAN mit GB oder IE, ein franzoesisches
eine NIR mit Schluesselzahl modulo 97 und eine IBAN mit FR; die Anschriften, die
Amtsbezeichnungen, die Aktenzeichen, die Datumsformate und die Rufnummern stehen
je Sprache in ihrer eigenen Gestalt. Drei Tore halten das fest: der Wortschatz
je Sprache (foreign_words), die Suche nach deutschen Merkmalen in einem fremden
Dokument (german_findings) und die Suche nach verlorenen Umlauten und Akzenten
(mark_findings). Jedes Tor arbeitet vom erzeugten Text rueckwaerts.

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

    TESTSET-DOC id=<id> language=<l> format=<f> doctype=<t> part=<p> spans=<n> traps=<n> bytes=<n> ms=<n> result=<w>
    TESTSET-SOURCE id=<id> language=<l> blocks=<n> result=too_thin_for_a_structure
    TESTSET-BLOCKED cell=<cell> reason=<grund>
    TESTSET-LANGUAGE language=<l> documents=<n> target=<n>
    TESTSET-GOLD lines=<n> carried=<n>
    TESTSET-TOTAL languages=<l,l> documents=<n> discarded=<n> spans=<n> zones=<n> lines=<n> ms=<n>

Exit 2 fuer falsche Argumente, eine Ablage im Baum, ein fehlendes Werkzeug, eine
fehlende Quelle oder eine verletzte Sollbesetzung. Exit 3, wenn Zellen durch eine
GEMESSENE fehlende Voraussetzung leer geblieben sind (etwa eine fehlende
Sprachdatei der Texterkennung): dann steht das Manifest mit allem, was wirklich
entstanden ist, und jede leere Zelle steht mit ihrem Grund darin. Sonst 0.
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
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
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
#: Welche Sprachen ein Lauf baut; ohne Angabe alle drei.
LANGUAGES_ENV: Final = "PII_TESTSET_LANGUAGES"
#: Die beiden fremden Werkzeuge; im Bild stehen sie unter ihren Debian-Pfaden.
SOFFICE_ENV: Final = "PII_SOFFICE"
DEFAULT_SOFFICE: Final = "/usr/bin/soffice"
TESSERACT_ENV: Final = "PII_TESSERACT"
DEFAULT_TESSERACT: Final = "tesseract"
#: Ein eigenes tessdata-Verzeichnis, falls die Sprachdatei nicht neben dem Binary liegt.
TESSDATA_ENV: Final = "PII_TESSDATA_DIR"
#: Wo das Bild die Sprachdateien ablegt (Debian-Paket tesseract-ocr-<sprache>).
DEFAULT_TESSDATA: Final = "/usr/share/tesseract-ocr/5/tessdata"
OCR_LANGUAGE: Final = "deu"

LANGUAGE: Final = "de"
#: Die drei Sprachen des Testsatzes; dieselbe Reihe wie sampling.json.
LANGUAGES: Final = ("de", "en", "fr")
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

#: Die Form der Goldzeilen aus reader_marks (Plan 04-24); Form 1 schreibt _gold_lines.
GOLD_FORM: Final = 2
#: So viele Zeichen Vorlagentext je Seite bilden den Rahmen einer Einsetzung (Regel F1).
FRAME_CHARS: Final = 24
#: Ab so vielen normalisierten Zeichen gilt ein Wert an jeder weiteren Stelle (Regel F2); kuerzere
#: Werte nur an Einsetzung und Rahmen-Folgestellen (F3, Owner-Grundsatz B).
LONG_VALUE: Final = 8
#: Wie viele Zeichen des Lesertexts je Seite hoechstens nach dem Rahmen abgesucht werden.
#: Gemessen am CI-Korpus: office_text setzt zwischen zwei Laeufe bis zu rund 60 Leerzeichen.
FRAME_REACH: Final = 400
#: So weit darf eine tolerant gefundene Stelle einer Einsetzung OHNE Rahmen (leerer Vorlagentext
#: links und rechts) von der Stelle liegen, die ihre Nachbarn erwarten (D-04-06, Plan 04-25).
#: Gemessen am 25.12.2026 am Entwicklungsteil: die Stellen ohne Rahmen lagen hoechstens 4 Zeichen
#: daneben; der Rahmen selbst ist 24 Zeichen lang, weiter reicht dieses Mass also nie.
TOLERANT_REACH: Final = FRAME_CHARS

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

#: Jede Vorlage des deutschen Teils; aus ihnen allein wird sein Wortschatz gebaut.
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

# -- die Vorlagen der englischen und der franzoesischen Dokumente (Plan 04-12) ------------------
#
# Amtssprache statt Uebersetzung. Keine dieser Zeilen ist die Uebersetzung der
# deutschen Zeile darueber: der englische Bescheid spricht von einem refund und
# einer national insurance number, der franzoesische von einem remboursement und
# einem numéro de sécurité sociale, und jede Anschrift steht in der Reihenfolge,
# die das jeweilige Land schreibt. Die Platzhalter heissen in allen drei Sprachen
# gleich, damit die achtzehn Gold-Stellen je Dokument dieselben bleiben und die
# Achsen des Berichts vergleichbar sind.

HEADER_TEMPLATE_EN: Final = "Case {file_number} · Officer {officer} · Subject {family_header}"
ADDRESS_TEMPLATE_EN: Final = "{salutation}\n{person_full}\n{house} {street}\n{city}\n{postcode}"
HEADINGS_EN: Final = {
    "bescheid": "Decision on the refund of fees",
    "ifg_antwort": "Your request under the Freedom of Information Act",
    "urteil": "Order of the tribunal in the administrative claim",
    "ratsvorlage": "Report to the cabinet committee",
    "protokoll": "Minutes of the meeting of the committee",
    "vermerk": "File note on the matter of the department",
    "buergerbrief": "Your representation to the council",
}
OPENINGS_EN: Final = {
    "bescheid": "Dear {salutation} {family}, your application has been decided after examination of the papers.",
    "ifg_antwort": "Dear {salutation} {family}, your request for access to the papers is granted in full.",
    "urteil": "In the claim of {salutation} {family} against the authority the tribunal makes the following order.",
    "ratsvorlage": "The committee is asked to resolve on the representation of {salutation} {family}.",
    "protokoll": "Present beside the officers of the authority was the applicant {salutation} {family}.",
    "vermerk": "The matter concerns the representation of {salutation} {family} to the department.",
    "buergerbrief": "Dear {salutation} {family}, thank you for your representation to the council.",
}
BODY_TEMPLATES_EN: Final = (
    "The fee will be refunded to the account {iban}; the date of receipt by the finance team governs.",
    (
        "The unique taxpayer reference {tax_id} was used for the case, "
        "and the national insurance number {social} is held on the file."
    ),
    "Please address any question to {email} or to {phone}. {postcode_only}",
    "{deadline} An appeal against this decision may be brought within one month. {court}",
    "The date of birth {birth} was taken from the identity document and checked against the file.",
)
FILLER_TEMPLATES_EN: Final = (
    "The papers were produced in full and were entered on the file.",
    "A hearing has taken place; the matter is therefore settled for good.",
    "The case was decided in the exercise of the discretion of the authority.",
    "The authority examined the statements and held no further condition to be needed.",
    "No further cost arises; the decision is given free of charge.",
)
TABLE_TEMPLATE_EN: Final = (
    "Annex 1\tCopy of the passport {id_card} of {second_full}\nAnnex 2\tStatement of account {bad_iban}"
)
ATTACHMENT_TEMPLATE_EN: Final = "List of annexes: authority of {second_initial}, submission of {third_plain}"
FOOTNOTE_TEMPLATE_EN: Final = "Handled in the office of {officer}; consulted with {third_full}."
SIGNATURE_TEMPLATE_EN: Final = "Yours sincerely\n{officer}\n{authority}"

HEADER_TEMPLATE_FR: Final = "Dossier {file_number} · Instruction {officer} · Objet {family_header}"
ADDRESS_TEMPLATE_FR: Final = "{salutation}\n{person_full}\n{house} {street}\n{postcode} {city}"
HEADINGS_FR: Final = {
    "bescheid": "Décision relative au remboursement des redevances",
    "ifg_antwort": "Votre demande de communication de documents administratifs",
    "urteil": "Ordonnance de la chambre dans le litige administratif",
    "ratsvorlage": "Projet de délibération pour la commission principale",
    "protokoll": "Procès-verbal de la séance de la commission",
    "vermerk": "Note de dossier relative à l'affaire du service",
    "buergerbrief": "Votre courrier adressé à l'administration",
}
OPENINGS_FR: Final = {
    "bescheid": "{salutation} {family}, votre demande est tranchée après examen des pièces du dossier.",
    "ifg_antwort": "{salutation} {family}, votre demande de communication des pièces reçoit une suite favorable.",
    "urteil": "Dans le litige opposant {salutation} {family} à l'administration, la chambre ordonne ce qui suit.",
    "ratsvorlage": "La commission est invitée à délibérer sur le courrier de {salutation} {family}.",
    "protokoll": "Était présente, outre les agents du service, la requérante {salutation} {family}.",
    "vermerk": "L'affaire porte sur le courrier de {salutation} {family} adressé au service.",
    "buergerbrief": "{salutation} {family}, nous accusons réception de votre courrier adressé à l'administration.",
}
BODY_TEMPLATES_FR: Final = (
    "La redevance est remboursée sur le compte {iban}; la date de réception par la régie fait foi.",
    (
        "Le numéro fiscal {tax_id} a été retenu pour l'instruction, "
        "et le numéro de sécurité sociale {social} figure au dossier."
    ),
    "Vos questions peuvent être adressées à {email} ou au {phone}. {postcode_only}",
    "{deadline} Un recours contre la présente décision peut être formé dans le délai d'un mois. {court}",
    "La date de naissance {birth} a été reprise de la pièce d'identité et vérifiée au dossier.",
)
FILLER_TEMPLATES_FR: Final = (
    "Les pièces ont été produites en totalité et inscrites au dossier.",
    "Une audition a eu lieu; les faits sont désormais établis de façon définitive.",
    "L'affaire a été tranchée dans l'exercice du pouvoir d'appréciation du service.",
    "Le service a vérifié les éléments déclarés et n'a retenu aucune charge supplémentaire.",
    "Aucun frais supplémentaire n'est dû; la décision est rendue à titre gracieux.",
)
TABLE_TEMPLATE_FR: Final = (
    "Annexe 1\tCopie de la carte d'identité {id_card} de {second_full}\nAnnexe 2\tRelevé de compte {bad_iban}"
)
ATTACHMENT_TEMPLATE_FR: Final = "Liste des annexes: pouvoir de {second_initial}, mémoire de {third_plain}"
FOOTNOTE_TEMPLATE_FR: Final = "Traité au service de {officer}; concertation avec {third_full}."
SIGNATURE_TEMPLATE_FR: Final = "Veuillez agréer mes salutations distinguées\n{officer}\n{authority}"


@dataclass(frozen=True, slots=True)
class Speech:
    """Alles, was eine Sprache des Testsatzes von einer anderen unterscheidet."""

    language: str
    #: Die Kennung der Texterkennung dieser Sprache (Debian-Paket tesseract-ocr-<ocr>).
    ocr: str
    header: str
    address: str
    headings: Mapping[str, str]
    openings: Mapping[str, str]
    bodies: tuple[str, ...]
    fillers: tuple[str, ...]
    table: str
    attachment: str
    footnote: str
    signature: str
    #: Die Woerter, an denen der Aufbau einer Quelle dieser Sprache erkannt wird.
    table_words: tuple[str, ...]
    footnote_words: tuple[str, ...]
    attachment_words: tuple[str, ...]
    #: Die Gestalt der Aktenzeichen dieser Sprache; der Erzeuger schreibt sie nicht selbst.
    file_number: str

    def templates(self) -> tuple[str, ...]:
        """Jede Vorlage dieser Sprache; aus ihnen allein wird ihr Wortschatz gebaut."""
        return (
            self.header,
            self.address,
            self.table,
            self.attachment,
            self.footnote,
            self.signature,
            *self.headings.values(),
            *self.openings.values(),
            *self.bodies,
            *self.fillers,
        )


SPEECH: Final = {
    "de": Speech(
        language="de",
        ocr="deu",
        header=HEADER_TEMPLATE,
        address=ADDRESS_TEMPLATE,
        headings=HEADINGS,
        openings=OPENINGS,
        bodies=BODY_TEMPLATES,
        fillers=FILLER_TEMPLATES,
        table=TABLE_TEMPLATE,
        attachment=ATTACHMENT_TEMPLATE,
        footnote=FOOTNOTE_TEMPLATE,
        signature=SIGNATURE_TEMPLATE,
        table_words=("tabelle",),
        footnote_words=("fußnote",),
        attachment_words=("anlage", "anhang"),
        file_number="{a}-1-{b}/2026",
    ),
    "en": Speech(
        language="en",
        ocr="eng",
        header=HEADER_TEMPLATE_EN,
        address=ADDRESS_TEMPLATE_EN,
        headings=HEADINGS_EN,
        openings=OPENINGS_EN,
        bodies=BODY_TEMPLATES_EN,
        fillers=FILLER_TEMPLATES_EN,
        table=TABLE_TEMPLATE_EN,
        attachment=ATTACHMENT_TEMPLATE_EN,
        footnote=FOOTNOTE_TEMPLATE_EN,
        signature=SIGNATURE_TEMPLATE_EN,
        table_words=("table",),
        footnote_words=("footnote",),
        attachment_words=("annex", "appendix", "enclosure", "attachment"),
        file_number="FOI-{b}-2026",
    ),
    "fr": Speech(
        language="fr",
        ocr="fra",
        header=HEADER_TEMPLATE_FR,
        address=ADDRESS_TEMPLATE_FR,
        headings=HEADINGS_FR,
        openings=OPENINGS_FR,
        bodies=BODY_TEMPLATES_FR,
        fillers=FILLER_TEMPLATES_FR,
        table=TABLE_TEMPLATE_FR,
        attachment=ATTACHMENT_TEMPLATE_FR,
        footnote=FOOTNOTE_TEMPLATE_FR,
        signature=SIGNATURE_TEMPLATE_FR,
        table_words=("tableau",),
        footnote_words=("note de bas de page", "note de renvoi"),
        attachment_words=("annexe", "pièce jointe", "pieces jointes"),
        file_number="{a}/{b}/2026",
    ),
}

#: Die Kennung der Texterkennung je Sprache; dieselbe Reihe wie SPEECH.
OCR_LANGUAGES: Final = {language: speech.ocr for language, speech in SPEECH.items()}

#: Die Zeichen, die eine Sprache wirklich tragen muss; ein ASCII-Ersatz ist ein Fehler.
REAL_LETTERS: Final = {
    "de": "äöüÄÖÜß",
    "en": "",
    "fr": "éèêàâçôûîïëùÉÈÀÇ",
}
#: Die ASCII-Schreibweisen, die genau diese Zeichen ersetzen wuerden; eine geschlossene
#: Liste, damit kein richtig geschriebenes Wort faelschlich genannt wird ("neue" traegt ue).
ASCII_TRAPS: Final = {
    "de": (
        "fuer",
        "ueber",
        "gebuehr",
        "gebuehren",
        "strasse",
        "grosse",
        "pruefung",
        "geprueft",
        "anhoerung",
        "massgeblich",
        "gruessen",
        "vorgaenge",
        "abschliessend",
        "pflichtgemaessem",
        "vollstaendig",
    ),
    "en": (),
    "fr": (
        "numero",
        "delai",
        "securite",
        "identite",
        "deliberation",
        "proces",
        "reception",
        "verifiee",
        "presente",
        "apres",
        "etre",
        "regie",
        "tranchee",
        "agreer",
        "requerante",
        "elements",
        "totalite",
        "definitive",
        "appreciation",
        "memoire",
        "piece",
        "pieces",
        "decision",
        "adressees",
        "adresse",
    ),
}

#: Wie viele lesbare Bloecke eine Quelle mindestens tragen muss, um als Struktur zu gelten.
#:
#: Der Erzeuger schreibt je Dokument mindestens so viele Rumpfabsaetze, wie bodies
#: lang ist. Eine Quelle, die weniger lesbare Bloecke traegt als das Dokument, das
#: sie formen soll, sagt ueber dessen Form nichts aus. Gemessen am 19.12.2026: fuenf
#: der sechs franzoesischen Quellen sind Scans ohne Textebene (0, 0, 1, 1 und 2
#: Bloecke, zwei davon nur der Stempel der Rechtmaessigkeitskontrolle), und die
#: duennste deutsche Quelle (de-protokoll-01) liegt mit 5 Bloecken genau auf der
#: Schwelle. Beides steht so in 04-12-SUMMARY.md.
MIN_SOURCE_BLOCKS: Final = len(BODY_TEMPLATES)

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
def merging() -> ModuleType:
    """ci/annotate/merge.py: das Nachbarprinzip, mit dem auch die Zusammenfuehrung verortet."""
    return _load("ci_annotate_merge", REPO_ROOT / "ci" / "annotate" / "merge.py")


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


def structure_of(source_id: str, text: str, language: str = LANGUAGE) -> Structure:
    """Der Aufbau eines Quelldokuments in Zahlen; der Wortlaut bleibt draussen.

    Die Woerter, an denen Tabelle, Fussnote und Anlagenverzeichnis erkannt werden,
    stehen je Sprache in SPEECH. Mit den deutschen Woertern allein bliebe ein
    englischer annex und eine franzoesische annexe unsichtbar, und die Struktur
    einer fremdsprachigen Quelle waere eine deutsche Vermutung ueber sie.
    """
    speech = speech_of(language)
    blocks = [part.strip() for part in re.split(r"\n\s*\n", text) if len(part.strip()) >= SENTENCE_FLOOR]
    lengths = [len(block) for block in blocks] or [0]
    lowered = text.casefold()
    return Structure(
        source_id=source_id,
        paragraphs=len(blocks),
        mean_length=sum(lengths) // len(lengths),
        has_table=bool(re.search(r"\t|\|\s", text)) or any(word in lowered for word in speech.table_words),
        has_footnote=any(word in lowered for word in speech.footnote_words)
        or bool(re.search(r"\n\s*\d{1,2}\s+[A-ZÄÖÜÀ-Ý]", text)),
        has_attachments=any(word in lowered for word in speech.attachment_words),
    )


def usable_structure(shape: Structure) -> bool:
    """Wahr genau dann, wenn die Quelle genug lesbare Bloecke traegt, um eine Form zu sein.

    Eine selbstverfasste Struktur gilt immer: sie ist als selbstverfasst benannt
    und behauptet nichts ueber eine Quelle.
    """
    return shape.origin != "real" or shape.paragraphs >= MIN_SOURCE_BLOCKS


def self_written_structure(doctype: str, language: str = LANGUAGE) -> Structure:
    """Der Aufbau fuer eine Zelle, fuer die die Quellentabelle kein Dokument traegt.

    04-08 hat gezaehlt, dass die oeffentliche Quellentabelle nicht jeden
    Dokumenttyp in jeder Sprache traegt (DE fehlt ratsvorlage, EN fehlen vier
    Typen, FR fehlen fuenf). Fuer diese Zellen ruht die Zusage Echtstruktur auf
    dieser selbstverfassten Struktur und ist schwaecher; sie steht deshalb mit
    origin self_written im Manifest, und das Manifest zaehlt beides je Sprache.
    """
    return Structure(
        source_id=f"self-written-{language}-{doctype}",
        paragraphs=6,
        mean_length=420,
        has_table=True,
        has_footnote=True,
        has_attachments=True,
        origin="self_written",
    )


def speech_of(language: str) -> Speech:
    """Die Sprachtafel einer Sprache; eine unbekannte Sprache bricht den Lauf ab."""
    held = SPEECH.get(language)
    if held is None:
        raise Refused(f"unbekannte Sprache {language!r}, dieser Erzeuger kennt {LANGUAGES}")
    return held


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
    language: str = LANGUAGE
    #: Die drei Kunstpersonen (synth.Person); reader_marks sucht ihren Nachnamen und ihre Initiale.
    persons: tuple[Any, ...] = ()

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


def _slots(seed: int, blocked: frozenset[str], language: str = LANGUAGE) -> dict[str, Insert | str]:
    """Die Werte eines Dokuments: drei Kunstpersonen, ihre Kennziffern und die sechs Fallen.

    Die Herkunftsgruppen der drei Personen haengen am Seed und nicht an der
    Sprache: dieselben acht Sprachraumgruppen stehen in allen drei Sprachen, und
    ein tuerkischer Name in einem britischen Bescheid ist genau der Fall, den die
    Messung sehen muss. Sprachabhaengig sind die Anrede, die Anschrift, die
    Rufnummer, die vier Kennziffern und die sechs Fallen.
    """
    module = synth()
    first, second, third = _persons(seed, language)
    where = module.address(seed, blocked, language)
    card = module.id_card(seed)
    traps = {trap.kind: trap for trap in module.traps(seed, language)}

    def gold(text: str, category: str, origin: str) -> Insert:
        return Insert(text=text, kind="gold", category=category, origin=origin)

    def trap(kind: str) -> Insert:
        found = traps[kind]
        return Insert(text=found.text, kind="trap", target=found.target, trap=kind)

    identifiers = _identifiers(module, seed, language, first, card)
    return {
        "file_number": speech_of(language).file_number.format(a=seed % 90 + 10, b=seed % 900 + 100),
        "salutation": first.salutation,
        "family_header": gold(first.family, "PERSON", first.origin),
        "person_full": gold(first.full, "PERSON", first.origin),
        "family": gold(first.family, "PERSON", first.origin),
        "street": gold(where.street, "STREET", first.origin),
        "house": gold(where.number, "HOUSE_NUMBER", first.origin),
        "postcode": gold(where.postcode, "PLZ", first.origin),
        "city": gold(where.city, "CITY", first.origin),
        "iban": gold(identifiers["iban"], "IBAN", first.origin),
        "tax_id": gold(identifiers["tax_id"], "TAX_ID", first.origin),
        "social": gold(identifiers["social"], "SOCIAL_NUMBER", first.origin),
        "email": gold(module.email(first, seed, language), "EMAIL", first.origin),
        "phone": gold(module.phone(seed, language), "PHONE", first.origin),
        "birth": gold(_birth_line(card.birth, language), "DATE_OF_BIRTH", first.origin),
        "id_card": gold(identifiers["id_card"], "ID_CARD", second.origin),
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


def _persons(seed: int, language: str = LANGUAGE) -> tuple[Any, Any, Any]:
    """Die drei Kunstpersonen eines Dokuments; _slots setzt sie ein, reader_marks sucht ihre Formen."""
    module = synth()
    origins = module.GROUPS
    return (
        module.person(seed, origins[seed % len(origins)], language),
        module.person(seed + 1, origins[(seed + 3) % len(origins)], language),
        module.person(seed + 2, origins[(seed + 5) % len(origins)], language),
    )


def _identifiers(module: ModuleType, seed: int, language: str, first: Any, card: Any) -> dict[str, str]:
    """Die vier Kennziffern eines Dokuments in der Gestalt, die seine Sprache fuehrt.

    Ein englisches Dokument traegt keine deutsche Steuer-Identifikationsnummer
    (T-04-33). Die Versicherungsnummer haengt im Deutschen am Anfangsbuchstaben
    des Namens und im Franzoesischen am Geburtsdatum; beides bleibt damit zur
    Person stimmig und ist keine beliebige Zahl.
    """
    if language == "de":
        return {
            "iban": module.iban(seed),
            "tax_id": module.tax_id(seed),
            "social": module.social_number(seed, module.ascii_initial(first.family)),
            "id_card": card.number,
        }
    if language == "en":
        return {
            "iban": module.iban_for(seed, "en"),
            "tax_id": module.utr(seed),
            "social": module.nino(seed),
            "id_card": module.passport(seed),
        }
    if language == "fr":
        return {
            "iban": module.iban_for(seed, "fr"),
            "tax_id": module.spi(seed),
            "social": module.nir(seed, card.birth),
            "id_card": module.cni(seed),
        }
    raise Refused(f"unbekannte Sprache {language!r}, dieser Erzeuger kennt {LANGUAGES}")


def _birth_line(mrz_date: str, language: str = LANGUAGE) -> str:
    """Das JJMMTT eines Ausweisblocks im Datumsformat der Sprache."""
    year, month, day = int(mrz_date[:2]), int(mrz_date[2:4]), int(mrz_date[4:6])
    if language == "de":
        return f"{day:02d}.{month:02d}.19{year:02d}"
    months = synth().MONTHS_OF.get(language)
    if months is None:
        raise Refused(f"unbekannte Sprache {language!r}, dieser Erzeuger kennt {LANGUAGES}")
    return f"{day} {months[month - 1]} 19{year:02d}"


def draft(
    doc_id: str,
    doctype: str,
    fmt: str,
    part: str,
    structure: Structure,
    blocked: frozenset[str],
    salt: int = 0,
    language: str = LANGUAGE,
) -> Draft:
    """Der Textbaum eines Dokuments: Gold in Kopfzeile, Rumpf, Tabelle, Fussnote und Anlagen.

    salt zieht fuer dieselbe Zelle ein anderes Dokument. Das ist kein Nachbessern
    einer verworfenen Datei: die verworfene bleibt verworfen, und an ihre Stelle
    tritt ein neues Dokument, damit die Sollbesetzung der Zelle haelt.
    """
    speech = speech_of(language)
    seed = _seed(doc_id) + salt * 1_000_003
    slots = _slots(seed, blocked, language)
    fillers = max(0, min(structure.paragraphs - len(speech.bodies) - 1, len(speech.fillers)))
    blocks = [
        Block("header", fill(speech.header, slots)),
        Block("address", fill(speech.address, slots)),
        Block("heading", fill(speech.headings[doctype], slots)),
        Block("paragraph", fill(speech.openings[doctype], slots)),
    ]
    blocks += [Block("paragraph", fill(template, slots)) for template in speech.bodies]
    blocks += [Block("paragraph", fill(template, slots)) for template in speech.fillers[:fillers]]
    blocks.append(Block("footnote", fill(speech.footnote, slots)))
    blocks.append(Block("table", fill(speech.table, slots)))
    blocks.append(Block("attachment", fill(speech.attachment, slots)))
    blocks.append(Block("signature", fill(speech.signature, slots)))
    made = Draft(
        doc_id=doc_id,
        doctype=doctype,
        fmt=fmt,
        part=part,
        structure=structure,
        blocks=tuple(blocks),
        language=language,
        persons=_persons(seed, language),
    )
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
def vocabulary(language: str = LANGUAGE) -> frozenset[str]:
    """Jedes Wort, das in einer Vorlage DIESER Sprache steht; der Rest ist fremd.

    Der Wortschatz ist je Sprache geschlossen und nie die Vereinigung aller drei:
    ein deutscher Satz in einem englischen Dokument wuerde sonst durch das Tor
    gehen, weil seine Woerter irgendwo in einer Vorlage stehen.
    """
    words: set[str] = set()
    for template in speech_of(language).templates():
        words |= set(_WORD.findall(_SLOT.sub(" ", template)))
    return frozenset(word.casefold() for word in words)


def _without_inserted(text: str, inserted: Iterable[str]) -> str:
    """Der Text ohne die eingesetzten Werte; was bleibt, ist Vorlagentext.

    Nur an Wortgrenzen. Ein schlichtes replace schneidet einen kurzen Wert auch
    mitten aus einem Vorlagenwort heraus: gemessen am 19.12.2026 am polnischen
    Nachnamen Lis, der aus "List of annexes" ein " t of annexes" machte, worauf
    das Wortschatz-Tor das Bruchstueck "t" als fremdes Wort meldete und den Lauf
    abbrach. Der Wert selbst wird weiter vollstaendig entfernt, laengster zuerst,
    damit ein Nachname nicht aus dem vollen Namen herausgeschnitten wird.
    """
    rest = text
    for value in sorted({value for value in inserted if value}, key=len, reverse=True):
        rest = re.sub(rf"(?<!\w){re.escape(value)}(?!\w)", " ", rest)
    return rest


def foreign_words(text: str, inserted: Iterable[str], language: str = LANGUAGE) -> tuple[str, ...]:
    """Jedes Wort des Textes, das weder in einer Vorlage steht noch ein eingesetzter Wert ist.

    Das Tor arbeitet vom erzeugten Text rueckwaerts: es kennt die Vorlagen und die
    eingesetzten Werte und nennt alles andere. Ein Satz aus einer Quelle kann es
    deshalb nicht passieren, auch wenn er keinen Namen traegt, der wie ein Name
    aussieht (T-04-23).
    """
    rest = _without_inserted(text, inserted)
    allowed = vocabulary(language)
    return tuple(word for word in _WORD.findall(rest) if word.casefold() not in allowed)


#: Woran ein deutsches Dokument in einem fremdsprachigen Text zu erkennen waere.
_GERMAN_COURT: Final = re.compile(r"\bAz\.\s*\d+\s+[A-Za-z]{1,4}\s+\d+/\d{2}\b")
_GERMAN_STREET_WORD: Final = re.compile(r"(?i)\b\w*(?:straße|strasse|weg|platz|allee|gasse)\b")
_ELEVEN_DIGITS: Final = re.compile(r"\b\d{11}\b")
_GERMAN_UMLAUTS: Final = "äöüÄÖÜß"


def german_findings(text: str, inserted: Iterable[str]) -> tuple[str, ...]:
    """Jede deutsche Kennziffer, jedes deutsche Aktenzeichen und jedes Strassenwort im Text.

    Die Gegenkontrolle zu T-04-33, und sie arbeitet mit einem ANDEREN Muster als
    die Umsetzung: sie sucht nicht nach dem, was eingesetzt wurde, sondern nach
    dem, was ein deutsches Dokument ausmacht. Die eingesetzten Werte werden
    vorher herausgenommen, weil eine Kunstperson aus der Gruppe de in jeder
    Sprache vorkommen darf und soll.
    """
    rest = _without_inserted(text, inserted)
    found: list[str] = []
    found += [f"german tax id {hit}" for hit in _ELEVEN_DIGITS.findall(rest) if synth().tax_id_valid(hit)]
    found += [f"german court file number {hit}" for hit in _GERMAN_COURT.findall(rest)]
    found += [f"german street word {hit}" for hit in _GERMAN_STREET_WORD.findall(rest)]
    found += [f"german umlaut {char}" for char in sorted({char for char in rest if char in _GERMAN_UMLAUTS})]
    return tuple(found)


def mark_findings(text: str, inserted: Iterable[str], language: str = LANGUAGE) -> tuple[str, ...]:
    """Jede Stelle, an der eine Sprache ihre eigenen Zeichen verloren hat.

    Zwei Seiten, nicht eine: die Zeichen, die wirklich dastehen muessen, und die
    ASCII-Schreibweisen, die sie ersetzt haetten. Die eingesetzten Werte werden
    herausgenommen, damit das Tor die VORLAGEN prueft und nicht einen Namen, der
    zufaellig einen Akzent traegt.
    """
    speech = speech_of(language)
    rest = _without_inserted(text, inserted)
    wanted = REAL_LETTERS[speech.language]
    found: list[str] = []
    if wanted and not any(char in wanted for char in rest):
        found.append(f"no real letter of {speech.language} anywhere in the text")
    # lower() und nicht casefold(): casefold loest ein scharfes s in ss auf, und damit
    # meldete dieses Tor das richtig geschriebene "maßgeblich" als die ASCII-Schreibweise
    # "massgeblich" (gemessen am 19.12.2026 an der Gegenkontrolle dieses Tors).
    lowered = rest.lower()
    found += [f"ascii spelling {word}" for word in ASCII_TRAPS[speech.language] if word in lowered]
    return tuple(found)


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


#: Wie lange nach dem Beenden auf das Ende des Prozesses gewartet wird, bevor der
#: Lauf ihn als nicht beendbar meldet. Ohne diese Grenze wartet ein Lauf auf einen
#: Prozess, den er nie beendet hat, und schweigt dabei (Owner 19.12.2026).
KILL_GRACE_S: Final = 20.0


def kill_group(pid: int) -> None:
    """Die ganze Prozessgruppe beenden, auf jedem Betriebssystem dieses Rechners.

    Gemessen am 19.12.2026, nach dem Eingriff des Owners: unter Windows gibt es
    kein killpg, und der frueher hier stehende fruehe Ruecksprung hat deshalb
    NICHTS beendet. Eine Zeitgrenze, die nichts beendet, ist keine Zeitgrenze:
    LibreOffice lief weiter, hielt sein Profil und jede weitere Instanz wartete
    auf die Sperre. Unter Windows beendet taskkill deshalb den ganzen Baum.
    """
    if sys.platform == "win32":
        killer = Path(os.environ.get("SYSTEMROOT") or "C:/Windows") / "System32" / "taskkill.exe"
        subprocess.run(  # noqa: S603 - festes Kommando des Systems, die PID kommt aus diesem Skript
            [str(killer), "/T", "/F", "/PID", str(pid)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=KILL_GRACE_S,
        )
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def run_group(argv: Sequence[str], timeout_s: float, env: Mapping[str, str] | None = None) -> str:
    """argv in einer eigenen Prozessgruppe: ok, timeout (Gruppe beendet) oder exit <code>.

    Nach einer ueberschrittenen Zeitgrenze wird der Baum beendet und NUR NOCH
    begrenzt auf sein Ende gewartet; laesst er sich nicht beenden, sagt der Lauf
    das (timeout_unkilled) und wartet nicht weiter. Beendet wird nur, was noch
    laeuft: ein taskkill nach jedem der vierhundert Aufrufe waere ein
    Fremdprozess je Dokument.
    """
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
        try:
            process.wait(timeout=KILL_GRACE_S)
        except subprocess.TimeoutExpired:
            return "timeout_unkilled"
        return "timeout"
    if process.poll() is None:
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


def tesseract_pdf(images: Sequence[Path], work: Path, language: str = LANGUAGE) -> tuple[str, bytes]:
    """Die Seitenbilder als durchsuchbare PDF: Tesseract baut Bild und Textebene.

    Gelesen wird immer mit dem Modell der Dokumentsprache; fehlt es, kommt die
    Datei gar nicht erst zustande (missing_ocr_data), statt mit einem fremden
    Modell gelesen zu werden.
    """
    listing = work / "pages.txt"
    listing.write_text("".join(f"{image.as_posix()}\n" for image in images), encoding="utf-8")
    target = work / "scan"
    env = {}
    named = os.environ.get(TESSDATA_ENV)
    if named:
        env["TESSDATA_PREFIX"] = named
    ocr = OCR_LANGUAGES[speech_of(language).language]
    argv = [tool(TESSERACT_ENV, DEFAULT_TESSERACT), str(listing), str(target), "-l", ocr, "pdf"]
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
    return tesseract_pdf(images, work, made.language)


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
    """Ein zu bauendes Dokument: Teil, Sprache, Format, Dokumenttyp und die Nummer in seiner Zelle."""

    part: str
    fmt: str
    doctype: str
    ordinal: int
    language: str = LANGUAGE

    @property
    def doc_id(self) -> str:
        return f"{self.language}-{self.part[:3]}-{self.fmt}-{self.doctype}-{self.ordinal:02d}"

    @property
    def cell(self) -> str:
        """Die gezaehlte Zelle dieses Dokuments; im Holdout ohne den Dokumenttyp (04-08)."""
        return cell_of(self.part, self.language, self.fmt, self.doctype)


def cell_of(part: str, language: str, fmt: str, doctype: str) -> str:
    """Der Name einer gezaehlten Zelle; die Sprache steht darin, sonst teilten sich zwei sie."""
    if part == "holdout":
        return f"{part}/{language}/{fmt}"
    return f"{part}/{language}/{fmt}/{doctype}"


def jobs(language: str = LANGUAGE) -> tuple[Job, ...]:
    """Jedes Dokument EINER Sprache, aus der Sollbesetzung von sampling.json gerechnet.

    Der Entwicklungsteil wird nach Sprache mal Format mal Dokumenttyp gezaehlt, der
    Holdout nur nach Sprache mal Format; dort gleicht der Dokumenttyp nur aus und
    laeuft deshalb reihum (strata.holdout_balance_only).
    """
    speech_of(language)
    made: list[Job] = []
    doctypes = tuple(sampling()["doctypes"])
    for part in PARTS:
        plan = sampling()[part]
        per_cell = int(plan["cells"]["documents_per_cell"][language])
        counted_by_doctype = "doctype" in plan["cells"]["axes"]
        for fmt in sampling()["formats"]:
            if counted_by_doctype:
                made += [
                    Job(part, fmt, doctype, number + 1, language) for doctype in doctypes for number in range(per_cell)
                ]
            else:
                made += [
                    Job(part, fmt, doctypes[number % len(doctypes)], number + 1, language) for number in range(per_cell)
                ]
    return tuple(made)


def all_jobs(languages: Sequence[str] = LANGUAGES) -> tuple[Job, ...]:
    """Jedes Dokument der genannten Sprachen, in der Reihenfolge von sampling.json."""
    return tuple(job for language in languages for job in jobs(language))


def structures(corpus: Path, language: str = LANGUAGE) -> dict[str, list[Structure]]:
    """Je Dokumenttyp die lesbaren Strukturen der Quellen dieser Sprache, sonst die selbstverfasste.

    Eine Quelle, die weniger lesbare Bloecke traegt als MIN_SOURCE_BLOCKS, wird
    hier nicht als Struktur gezaehlt: gemessen am 19.12.2026 sind fuenf der sechs
    franzoesischen Quellen Scans ohne Textebene, und ihre Zahlen sagen ueber die
    Form eines Dokuments nichts. Fuer solche Zellen tritt die selbstverfasste
    Struktur ein, und sie steht als solche im Manifest.
    """
    found: dict[str, list[Structure]] = {doctype: [] for doctype in sampling()["doctypes"]}
    for entry in source_table()["documents"]:
        if entry["language"] != language or entry["doctype"] not in found:
            continue
        path = corpus / f"{entry['id']}.{entry['format']}"
        if not path.is_file():
            raise Refused(f"die Quelle {path.name} liegt nicht in {corpus.name}")
        shape = structure_of(entry["id"], source_text(path), language)
        if usable_structure(shape):
            found[entry["doctype"]].append(shape)
        else:
            print(
                f"TESTSET-SOURCE id={entry['id']} language={language} blocks={shape.paragraphs} "
                f"result=too_thin_for_a_structure",
                flush=True,
            )
    for doctype, holds in found.items():
        if not holds:
            holds.append(self_written_structure(doctype, language))
    return found


def source_texts(corpus: Path, language: str = LANGUAGE) -> list[str]:
    """Der Text jeder Quelle dieser Sprache; daraus wird ihre Sperrliste gezogen."""
    texts = []
    for entry in source_table()["documents"]:
        if entry["language"] != language:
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


def _inserted(made: Draft) -> list[str]:
    """Jeder Wert, den dieser Erzeuger in das Dokument gesetzt hat."""
    return [piece.insert.text for block in made.blocks for piece in block.pieces if piece.insert is not None]


def judge(made: Draft, source: str) -> tuple[str, float, tuple[str, ...]]:
    """personal_data, der gemessene woertliche Anteil und die fremden Woerter des Dokuments."""
    foreign = foreign_words(made.text, _inserted(made), made.language)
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


def spans_of(made: Draft, language: str = "") -> tuple[Any, ...]:
    """Die Gold-Spannen als metrics.Span; die Form jeder Spanne wird dort geprueft."""
    span = metrics().Span
    held = language or made.language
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
            language=held,
            level="E1",
        )
        for mark in made.gold
    )


# -- das Gold in den Koordinaten des Lesertexts (Plan 04-24) ------------------------------------
#
# Die Offsets der Marken gehoeren zum Text des Erzeugers. Gemessen wird aber am Text, den ein
# Leser aus der Datei holt, und dort steht ein Wert oft mehr als einmal: die Kopfzeile auf jeder
# Seite einer Scan-PDF, in jedem Kopfteil eines docx. Jede dieser Stellen muss geschwaerzt
# werden, also ist jede eine eigene Gold-Spanne (04-ANNOTATION.md G-1, Owner-Grundsatz B).


@dataclass(frozen=True, slots=True)
class ReaderMark:
    """Eine Gold-Spanne oder ein Fehlalarmziel im Lesertext, oder unverortet im Erzeugertext."""

    kind: str
    #: Im Lesertext, wenn placed; sonst die Stelle der Einsetzung im Erzeugertext.
    start: int
    end: int
    #: Der eingesetzte Wert, nie die Lesart; bei Regel N die Namensform.
    text: str
    #: Die Zeichenkette des Lesertexts an start:end; leer, wenn unverortet.
    read: str
    #: 0 fuer die Einsetzung, 1 bis n fuer ihre Folgestellen.
    occurrence: int
    source_start: int
    source_end: int
    category: str
    origin: str
    target: str
    trap: str
    placed: bool
    #: insert, F1 (Rahmen), F2 (langer Wert) oder N (Namensform einer Person des Dokuments).
    rule: str
    #: Wahr, wenn der Lesertext den Wert nur ueber einen Zeilenumbruch traegt (Regel U).
    wrapped: bool = False
    #: Warum ein Eintrag unverortet blieb: zeichen, vergeben oder fehlt; sonst leer.
    cause: str = ""
    #: D-04-06 Weg a: so viele Abweichungen hat die Lesart read vom Wert text (0, wenn exakt).
    read_deviations: int = 0

    @property
    def coords(self) -> str:
        return "reader" if self.placed else "source"


@dataclass(frozen=True, slots=True)
class ReaderGold:
    """Was reader_marks ueber ein Dokument weiss: die Marken und was es nur gezaehlt hat."""

    marks: tuple[ReaderMark, ...]
    #: Je weitere exakte Stelle eines kurzen Werts oder einer Hausnummer ihre Kategorie (F3).
    short_unmarked: tuple[str, ...] = ()

    @property
    def gold(self) -> tuple[ReaderMark, ...]:
        return tuple(mark for mark in self.marks if mark.kind == "gold")

    @property
    def zones(self) -> tuple[ReaderMark, ...]:
        return tuple(mark for mark in self.marks if mark.kind == "trap")


def _frame_key(text: str) -> str:
    """Ein Rahmen ohne alles, was ein Leser anders setzt: nur Buchstaben und Ziffern, normalisiert.

    Gemessen am 25.12.2026 an ci-de-pdf_scan-urteil: die Texterkennung liest den Mittelpunkt
    der Kopfzeile als Bindestrich, und office_text setzt zwischen zwei Laeufe beliebig viel
    Leerraum. Ein Vergleich mit Satzzeichen und Leerraum faende die Kopfzeile auf Seite 2 nie.
    """
    return "".join(char for char in match().normalise(text).text if char.isalnum())


def _frames(made: Draft) -> dict[int, tuple[str, str]]:
    """Je Einsetzung (Erzeugerstelle) ihr Rahmen: Vorlagentext links und rechts, je bis FRAME_CHARS.

    Der Rahmen reicht bis zur naechsten Einsetzung oder zum Blockrand. Auch ein schlichter
    Fuellwert (Anrede, Aktenzeichen) ist eine Einsetzung und begrenzt ihn.
    """
    found: dict[int, tuple[str, str]] = {}
    offset = 0
    for block in made.blocks:
        at = offset
        pieces = block.pieces
        for index, piece in enumerate(pieces):
            if piece.insert is not None and piece.insert.kind in ("gold", "trap"):
                before = pieces[index - 1] if index > 0 else None
                after = pieces[index + 1] if index + 1 < len(pieces) else None
                left = before.text if before is not None and before.insert is None else ""
                right = after.text if after is not None and after.insert is None else ""
                found[at] = (_frame_key(left[-FRAME_CHARS:]), _frame_key(right[:FRAME_CHARS]))
            at += len(piece.text)
        offset = at + 1
    return found


def _key_before(text: str, start: int, length: int) -> str:
    """Die letzten length Buchstaben und Ziffern des Lesertexts vor start, normalisiert."""
    taken = text[max(0, start - FRAME_REACH) : start]
    return _frame_key(taken)[-length:] if length else ""


def _key_after(text: str, end: int, length: int) -> str:
    """Die ersten length Buchstaben und Ziffern des Lesertexts nach end, normalisiert."""
    taken = text[end : end + FRAME_REACH]
    return _frame_key(taken)[:length] if length else ""


def _in_frame(text: str, spot: tuple[int, int], frame: tuple[str, str]) -> bool:
    """Wahr, wenn der Lesertext um spot denselben Rahmen traegt; ein leerer Rahmen sagt nichts."""
    left, right = frame
    if not left and not right:
        return False
    if left and _key_before(text, spot[0], len(left)) != left:
        return False
    return not right or _key_after(text, spot[1], len(right)) == right


def _touches(first: tuple[int, int], second: tuple[int, int]) -> bool:
    return first[0] < second[1] and second[0] < first[1]


def _at(text: str, spot: tuple[int, int], zone: tuple[int, int]) -> bool:
    """Wahr, wenn spot in zone liegt oder nur durch Leerraum von ihr getrennt ist (Ausschluss A)."""
    if _touches(spot, zone):
        return True
    gap = text[zone[1] : spot[0]] if spot[0] >= zone[1] else text[spot[1] : zone[0]]
    return not gap.strip()


@dataclass(frozen=True, slots=True)
class _Spot:
    """Eine Stelle in der Form, die place_document von find erwartet."""

    start: int
    end: int


#: Ein Zeilenumbruch zwischen zwei Zeichen eines Werts: Trennstrich davor, Einrueckung danach.
_BREAK: Final = r"-?[ ]*\n[ \n]*"


@cache
def _wrap_pattern(needle: str) -> re.Pattern[str]:
    """Der normalisierte Wert mit einem moeglichen Zeilenumbruch an jeder Fuge (Regel U).

    Ein Leerzeichen des Werts darf ein Umbruch mit Leerraum davor und danach sein, zwischen
    zwei anderen Zeichen darf ein Umbruch stehen. Ein schlichtes Leerzeichen an einer Fuge
    ohne Leerzeichen ist KEIN Umbruch: dort laege ein anderer Wert.
    """
    parts: list[str] = []
    for index, char in enumerate(needle):
        if char == " ":
            parts.append(r"(?: |[ ]*\n[ \n]*)")
            continue
        if index and needle[index - 1] != " ":
            parts.append(rf"(?:{_BREAK})?")
        parts.append(re.escape(char))
    return re.compile("".join(parts))


def _wrapped_spots(text: str, value: str) -> list[tuple[int, int]]:
    """Jede Stelle, an der der Lesertext den Wert nur ueber einen Zeilenumbruch traegt (Regel U).

    Gesucht wird im normalisierten Text (match.normalise), in dem nur die Zeichen, die im
    Lesertext ein Zeilenumbruch sind, als Umbruch markiert bleiben. Eine Fundstelle gilt nur,
    wenn find_spans mit max_deviations=0 ihre Zeichenkette genau dort wiederfindet: so steht
    sie als read im Gold und der exakte Abgleich findet sie spaeter auch.
    """
    module = match()
    needle = module.normalise(value).text
    hay = module.normalise(text)
    if not needle or "\n" not in text:
        return []
    marked = "".join(
        "\n" if text[origin] in "\r\n" else char for char, origin in zip(hay.text, hay.offsets, strict=True)
    )
    found: list[tuple[int, int]] = []
    for hit in _wrap_pattern(needle).finditer(marked):
        if "\n" not in hit.group(0):
            continue
        start, end = hay.origin(hit.start(), hit.end())
        read = text[start:end]
        if any(
            (int(spot.start), int(spot.end)) == (start, end) for spot in module.find_spans(text, read, max_deviations=0)
        ):
            found.append((start, end))
    return found


def _reader_spots(text: str, value: str) -> list[tuple[int, int]]:
    """Jede allein stehende Stelle eines Werts: exakt (max_deviations=0) oder ueber einen Umbruch."""
    standalone = merging()._standalone
    exact = [(int(found.start), int(found.end)) for found in match().find_spans(text, value, max_deviations=0)]
    wrapped = _wrapped_spots(text, value)
    spots = exact + [spot for spot in wrapped if not any(_touches(spot, other) for other in exact)]
    return sorted(spot for spot in spots if standalone(text, spot[0], spot[1]))


def _exact_find(text: str, value: str) -> list[_Spot]:
    """Das find fuer place_document: dieselben Stellen, in der Form, die merge.py erwartet."""
    return [_Spot(start, end) for start, end in _reader_spots(text, value)]


def _is_wrapped(text: str, value: str, spot: tuple[int, int]) -> bool:
    """Wahr, wenn nur Regel U diese Stelle findet, der exakte Abgleich allein nicht."""
    return all(
        (int(found.start), int(found.end)) != spot for found in match().find_spans(text, value, max_deviations=0)
    )


def _cause(text: str, value: str, taken: Sequence[tuple[int, int]]) -> str:
    """Warum ein Eintrag keine Stelle bekam: zeichen (nur tolerant lesbar), vergeben, fehlt."""
    if _reader_spots(text, value):
        return "vergeben"
    standalone = merging()._standalone
    tolerant = [
        (int(found.start), int(found.end))
        for found in match().find_spans(text, value)
        if standalone(text, int(found.start), int(found.end))
    ]
    if any(not any(_touches(spot, other) for other in taken) for spot in tolerant):
        return "zeichen"
    return "fehlt"


def _inserted_mark(mark: Mark, spot: tuple[int, int] | None, text: str, deviations: int = 0) -> ReaderMark:
    """Die Einsetzung selbst: im Lesertext, wenn place_document oder die Leseform sie verortet hat."""
    start, end = spot if spot is not None else (mark.start, mark.end)
    read = text[start:end] if spot is not None else ""
    return ReaderMark(
        kind=mark.kind,
        start=start,
        end=end,
        text=mark.text,
        read=read,
        occurrence=0,
        source_start=mark.start,
        source_end=mark.end,
        category=mark.category,
        origin=mark.origin,
        target=mark.target,
        trap=mark.trap,
        placed=spot is not None,
        rule="insert",
        wrapped=spot is not None and not deviations and _is_wrapped(text, mark.text, spot),
        read_deviations=deviations,
    )


# -- D-04-06 Weg a: die Leseform eines Werts, den die Texterkennung anders liest (Plan 04-25) ----
#
# Owner 25.12.2026, woertlich "A": text bleibt der eingesetzte Originalwert, read ist die exakte
# Lesart an der vom Rahmen erwarteten Stelle, beim Bau tolerant gefunden und mit der Zahl der
# Abweichungen vermerkt. Die Toleranz gilt nur hier beim Bau; der gespeicherte Befund ist exakt,
# und der spaetere Abgleich bleibt bei max_deviations=0.


def _side_deviations(key: str, near: Callable[[int], str]) -> int:
    """Die wenigsten Abweichungen zwischen einer Rahmenseite und dem Lesertext an derselben Seite.

    Verglichen wird mit Ausschnitten von der Laenge der Seite plus und minus der Toleranz, weil
    eine Texterkennung ein Zeichen auch einfuegen oder auslassen kann.
    """
    module = match()
    budget = module.allowed_deviations(key)
    return min(
        int(module._joker_distance(key, near(length), budget))
        for length in range(max(1, len(key) - budget), len(key) + budget + 1)
    )


def _frame_agrees(text: str, spot: tuple[int, int], frame: tuple[str, str]) -> bool | None:
    """Ob der Lesertext um spot den Rahmen traegt, je Seite mit der Toleranz von match.py.

    None, wenn der Rahmen leer ist: dann sagt er nichts, und nur die Naehe zur Erwartung der
    Nachbarn entscheidet (TOLERANT_REACH).
    """
    left, right = frame
    if not left and not right:
        return None
    allowed = match().allowed_deviations
    if left and _side_deviations(left, lambda length: _key_before(text, spot[0], length)) > allowed(left):
        return False
    return not right or _side_deviations(right, lambda length: _key_after(text, spot[1], length)) <= allowed(right)


def _tolerant_spots(
    text: str,
    entries: Sequence[Mapping[str, Any]],
    placed: Mapping[int, tuple[int, int]],
    frames: Sequence[tuple[str, str]],
) -> dict[int, tuple[int, int, int]]:
    """Je Einsetzung ohne exakte Stelle hoechstens eine tolerante: Index -> (start, end, Abweichungen).

    Dasselbe Nachbarprinzip wie place_document (ci/annotate/merge.py): der Eintrag, der im
    Erzeugertext am naechsten an einem verorteten steht, ist zuerst dran, und erwartet wird die
    Stelle des Nachbarn plus derselbe Abstand. Eine tolerante Stelle gilt nur, wenn

    1. sie frei ist, fuer sich steht und mindestens eine Abweichung hat (sonst waere sie exakt);
    2. sie der Erwartung naeher liegt als jeder andere Kandidat (ein Gleichstand bleibt offen);
    3. der Rahmen der Einsetzung um sie herum steht, je Seite mit der Toleranz von match.py, oder
       der Rahmen leer ist und sie hoechstens TOLERANT_REACH Zeichen neben der Erwartung liegt;
    4. find_spans mit max_deviations=0 ihre Lesart genau dort wiederfindet.

    Alles andere bleibt unverortet und gezaehlt: lieber eine offene Zaehlung als eine geratene Stelle.
    """
    module = match()
    merge = merging()
    held = dict(placed)
    found: dict[int, tuple[int, int, int]] = {}
    waiting = [index for index in range(len(entries)) if index not in held]
    while waiting:
        _, index, expected = min(merge._expected(entries, held, index) for index in waiting)
        waiting.remove(index)
        candidates = sorted(
            (
                (int(spot.start), int(spot.end), int(spot.deviations))
                for spot in module.find_spans(text, str(entries[index]["text"]))
                if int(spot.deviations) > 0
                and merge._standalone(text, int(spot.start), int(spot.end))
                and not any(_touches((int(spot.start), int(spot.end)), other) for other in held.values())
            ),
            key=lambda candidate: abs(candidate[0] - expected),
        )
        if not candidates:
            continue
        start, end, deviations = candidates[0]
        if len(candidates) > 1 and abs(candidates[1][0] - expected) <= abs(start - expected):
            continue
        agrees = _frame_agrees(text, (start, end), frames[index])
        if agrees is False or (agrees is None and abs(start - expected) > TOLERANT_REACH):
            continue
        exact = module.find_spans(text, text[start:end], max_deviations=0)
        if not any((int(spot.start), int(spot.end)) == (start, end) for spot in exact):
            continue
        held[index] = (start, end)
        found[index] = (start, end, deviations)
    return found


def _is_long(value: str) -> bool:
    """Regel F2: ab LONG_VALUE normalisierten Zeichen gilt ein Wert an jeder weiteren Stelle."""
    return len(match().normalise(value).text) >= LONG_VALUE


def _name_forms(made: Draft, values: Mapping[str, list[int]]) -> dict[str, int]:
    """Regel N: Nachname allein und Initiale jeder Person, die nicht selbst eingesetzt sind.

    Zurueck kommt je Namensform die Marke der Einsetzung, an der sie haengt: der volle Name
    derselben Person. Eine Form, die schon als Wert eingesetzt ist (der Nachname der ersten
    Person, die Initiale der zweiten), laeuft ueber ihre eigene Einsetzung.
    """
    found: dict[str, int] = {}
    for person in made.persons:
        owner = next(
            (index for index, mark in enumerate(made.marks) if mark.kind == "gold" and mark.text == person.full), None
        )
        if owner is None:
            continue
        for form in (person.family, person.initial):
            if form not in values and form not in found:
                found[form] = owner
    return found


def reader_marks(made: Draft, text: str) -> ReaderGold:
    """Gold und Fallen eines Dokuments in den Koordinaten seines Lesertexts, mit Folgestellen.

    1. Jede Einsetzung (Gold und Falle) bekommt hoechstens eine Stelle, in Erzeugerreihenfolge
       mit dem Nachbarprinzip aus ci/annotate/merge.py (place_document); Kandidaten sind die
       allein stehenden exakten Stellen ihres Werts, auch ueber einen Zeilenumbruch (Regel U).
       Was exakt keine Stelle findet, bekommt seine Leseform nach D-04-06 (Weg a, _tolerant_spots):
       die exakte Lesart an der Stelle, die Nachbarn und Rahmen erwarten, mit der Zahl der
       Abweichungen. Was auch so keine Stelle findet, bleibt mit Erzeugerkoordinaten, placed
       False, und nennt den Grund.
    2. Jede weitere allein stehende Stelle eines Gold-Werts, die keine vergebene Stelle und
       keine Falle beruehrt (Ausschluss A, Owner-Grundsatz A):
       - F1: traegt sie denselben Rahmen wie eine Einsetzung des Werts, ist sie deren Folgestelle;
       - F2: sonst ist sie Folgestelle, wenn der Wert mindestens LONG_VALUE Zeichen hat;
       - F3: sonst, und fuer jede Hausnummer immer, wird sie nur gezaehlt (Owner-Grundsatz B).
    3. Regel N: Nachname allein und Initiale jeder der drei Personen sind PERSON-Gold nach
       denselben Regeln; der Nachname in einem vollen Namen beruehrt dessen Stelle und ist keine
       eigene Spanne (Owner-Grundsatz C).

    Laengere Werte gehen vor kuerzeren, damit ein voller Name seine Stelle bekommt, bevor sein
    Nachname sie fuer sich beanspruchen kann.
    """
    marks = list(made.marks)
    entries = [{"start": mark.start, "end": mark.end, "text": mark.text} for mark in marks]
    spots = merging().place_document(text, entries, _exact_find)
    frames = _frames(made)
    read = _tolerant_spots(text, entries, spots, [frames[mark.start] for mark in marks])
    located = [
        _inserted_mark(mark, (read[index][0], read[index][1]), text, read[index][2])
        if index in read
        else _inserted_mark(mark, spots.get(index), text)
        for index, mark in enumerate(marks)
    ]
    taken = [(mark.start, mark.end) for mark in located if mark.placed and mark.kind == "gold"]
    zones = [(mark.start, mark.end) for mark in located if mark.placed and mark.kind == "trap"]
    zones += _unplaced_zones(text, marks, located, taken)
    values: dict[str, list[int]] = {}
    for index, mark in enumerate(marks):
        if mark.kind == "gold":
            values.setdefault(mark.text, []).append(index)
    forms = _name_forms(made, values)
    copies: dict[int, list[tuple[int, int, str, str]]] = {}
    short: list[str] = []
    everything = [(value, owners, "") for value, owners in values.items()]
    everything += [(form, [owner], "N") for form, owner in forms.items()]
    for value, owners, rule in sorted(everything, key=lambda item: (-len(item[0]), item[0])):
        for spot in _reader_spots(text, value):
            if any(_touches(spot, other) for other in taken) or any(_at(text, spot, zone) for zone in zones):
                continue
            category = marks[owners[0]].category
            framed = next((index for index in owners if _in_frame(text, spot, frames[marks[index].start])), None)
            if category == "HOUSE_NUMBER":
                short.append(category)
                continue
            if not rule and framed is not None:
                copies.setdefault(framed, []).append((spot[0], spot[1], "F1", value))
            elif _is_long(value):
                copies.setdefault(owners[0], []).append((spot[0], spot[1], rule or "F2", value))
            else:
                short.append(category)
                continue
            taken.append(spot)
    gold: list[ReaderMark] = []
    for index, mark in enumerate(marks):
        if mark.kind != "gold":
            continue
        held = located[index]
        if not held.placed:
            held = replace(held, cause=_cause(text, mark.text, taken + zones))
        gold.append(held)
        for number, (start, end, rule, value) in enumerate(sorted(copies.get(index, [])), start=1):
            gold.append(
                ReaderMark(
                    kind="gold",
                    start=start,
                    end=end,
                    text=value,
                    read=text[start:end],
                    occurrence=number,
                    source_start=mark.start,
                    source_end=mark.end,
                    category=mark.category,
                    origin=mark.origin,
                    target="",
                    trap="",
                    placed=True,
                    rule=rule,
                    wrapped=_is_wrapped(text, value, (start, end)),
                )
            )
    traps = [located[index] for index, mark in enumerate(marks) if mark.kind == "trap"]
    return ReaderGold(marks=(*gold, *traps), short_unmarked=tuple(sorted(short)))


def _unplaced_zones(
    text: str, marks: Sequence[Mark], located: Sequence[ReaderMark], taken: Sequence[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Die Stellen einer Falle, die keine exakte Stelle fand, nach dem toleranten Abgleich.

    Sie werden nur fuer den Ausschluss A gebraucht und nie als verortet geschrieben: eine
    Falle, die die Texterkennung zerliest, soll trotzdem keine Folgestelle in sich tragen.
    """
    found: list[tuple[int, int]] = []
    for mark, held in zip(marks, located, strict=True):
        if mark.kind != "trap" or held.placed:
            continue
        for spot in match().find_spans(text, mark.text):
            place = (int(spot.start), int(spot.end))
            if not any(_touches(place, other) for other in taken):
                found.append(place)
    return found


def _gold_lines_v2(made: Draft, located: ReaderGold) -> list[str]:
    """Der Goldstandard der Form 2: Lesertext-Koordinaten, Lesart, Folgestellen, Erzeugerstelle."""
    lines = []
    for mark in located.gold:
        lines.append(
            json.dumps(
                {
                    "type": "gold",
                    "doc_id": made.doc_id,
                    "form": GOLD_FORM,
                    "coords": mark.coords,
                    "placed": mark.placed,
                    "start": mark.start,
                    "end": mark.end,
                    "text": mark.text,
                    "read": mark.read,
                    "read_deviations": mark.read_deviations,
                    "occurrence": mark.occurrence,
                    "source_start": mark.source_start,
                    "source_end": mark.source_end,
                    "category": mark.category,
                    "origin": mark.origin,
                    "rule": mark.rule,
                    "doctype": made.doctype,
                    "format": made.fmt,
                    "language": made.language,
                    "level": "E1",
                },
                ensure_ascii=False,
            )
        )
    for mark in located.zones:
        lines.append(
            json.dumps(
                {
                    "type": "zone",
                    "doc_id": made.doc_id,
                    "form": GOLD_FORM,
                    "coords": mark.coords,
                    "placed": mark.placed,
                    "start": mark.start,
                    "end": mark.end,
                    "read": mark.read,
                    "read_deviations": mark.read_deviations,
                    "occurrence": mark.occurrence,
                    "source_start": mark.source_start,
                    "source_end": mark.source_end,
                    "target": mark.target,
                    "trap": mark.trap,
                },
                ensure_ascii=False,
            )
        )
    return lines


#: Was eine Goldzeile der Form 2 ueber ihr Dokument sagt; ein Manifest, das je Datei eine Zeile
#: fuehrt (ci/corpus/ci_corpus.json), traegt es dort und nicht in jedem Eintrag (Plan 04-25).
DOCUMENT_FIELDS: Final = ("type", "doc_id", "doctype", "format", "language", "level")


def manifest_entries(made: Draft, located: ReaderGold) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Gold- und Fallen-Eintraege der Form 2 fuer ein Manifest mit einer Zeile je Datei.

    Dieselben Felder wie _gold_lines_v2, ohne die Felder des Dokuments: es gibt eine Form 2,
    und die steht hier, damit build_ci_corpus.py und regold.py sie nicht nachbauen.
    """
    gold: list[dict[str, Any]] = []
    traps: list[dict[str, Any]] = []
    for line in _gold_lines_v2(made, located):
        held = json.loads(line)
        entry = {key: value for key, value in held.items() if key not in DOCUMENT_FIELDS}
        (gold if held["type"] == "gold" else traps).append(entry)
    return gold, traps


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(outdir: Path, corpus: Path, languages: Sequence[str] = LANGUAGES) -> tuple[list[Built], list[str], int]:
    """Den Testsatz der genannten Sprachen bauen: Dateien nach outdir, Manifestzeilen zurueck."""
    skipped = blocked_cells(languages)
    folder = outdir / DOCUMENTS
    folder.mkdir(parents=True, exist_ok=True)
    gold_lines: list[str] = []
    rows: list[Built] = []
    discarded: list[str] = []
    work = Path(tempfile.mkdtemp(prefix="testset-work-"))
    try:
        for language in languages:
            plan = structures(corpus, language)
            blocked = synth().blocklist(source_texts(corpus, language), language)
            for job in jobs(language):
                if job.cell in skipped:
                    continue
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
    _write_gold(outdir, gold_lines, languages)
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
    made = draft(job.doc_id, job.doctype, job.fmt, job.part, structure, blocked, salt, job.language)
    source = _source_of(structure, corpus)
    personal, share, foreign = judge(made, source)
    strange = german_findings(made.text, _inserted(made)) if job.language != LANGUAGE else ()
    if strange:
        raise Refused(f"{job.doc_id} traegt deutsche Merkmale: {sorted(set(strange))[:5]}")
    marks = mark_findings(made.text, _inserted(made), job.language)
    if marks:
        raise Refused(f"{job.doc_id} hat die Zeichen seiner Sprache verloren: {sorted(set(marks))[:5]}")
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
    read = extracted_text(target, job.fmt)
    ok, found, missing = control(made, read)
    if not ok:
        target.unlink(missing_ok=True)
        reason = "control_failed:" + "+".join(missing)
        _say(made, found, reason, int((time.monotonic() - started) * 1000))
        return None
    # Seit Plan 04-24 schreibt der Bau Goldzeilen der Form 2: jede Stelle im Lesertext der
    # Datei, auch die Kopfzeile auf Seite 2. Manifest und Zaehlungen folgen diesen Zeilen.
    located = reader_marks(made, read)
    gold_lines += _gold_lines_v2(made, located)
    _say(made, len(located.gold), "ok", int((time.monotonic() - started) * 1000), len(data))
    return Built(
        name=name,
        doc_id=job.doc_id,
        sha256=digest(data),
        bytes=len(data),
        part=job.part,
        language=job.language,
        format=job.fmt,
        doctype=job.doctype,
        source_id=structure.source_id,
        structure_source=structure.origin,
        derivative_may_be_published=_flag_of(structure.source_id),
        verbatim_share=share,
        personal_data=personal,
        public=_public(personal, share, _flag_of(structure.source_id)),
        gold_spans=len(located.gold),
        gold_counts=_counts(mark.category for mark in located.gold),
        origin_counts=_counts(mark.origin for mark in located.gold),
        trap_counts=_counts(mark.trap for mark in located.zones),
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
                    "language": made.language,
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


def _carried_gold(target: Path, built: Sequence[str]) -> list[str]:
    """Die Gold-Zeilen eines fruehren Laufs, deren Dokument eine nicht gebaute Sprache traegt.

    Eine Zone-Zeile traegt keine Sprache; sie haengt an ihrem Dokument, also wird
    sie an der Kennung des Dokuments erkannt und mit ihm uebernommen.
    """
    if not target.is_file():
        return []
    keep: list[str] = []
    names = {language for language in LANGUAGES if language not in set(built)}
    for line in target.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        held = json.loads(line)
        language = held.get("language") or str(held.get("doc_id", "")).split("-")[0]
        if language in names:
            keep.append(line)
    return keep


def _write_gold(outdir: Path, lines: Sequence[str], built: Sequence[str] = LANGUAGES) -> None:
    target = outdir / GOLD
    carried = _carried_gold(target, built)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text("".join(f"{line}\n" for line in [*carried, *lines]), encoding="utf-8", newline="\n")
    os.replace(temporary, target)
    print(f"TESTSET-GOLD lines={len(lines)} carried={len(carried)}", flush=True)


def _say(made: Draft, spans: int, result: str, ms: int, size: int = 0) -> None:
    print(
        f"TESTSET-DOC id={made.doc_id} language={made.language} format={made.fmt} doctype={made.doctype} "
        f"part={made.part} spans={spans} traps={len(made.zones)} bytes={size} ms={ms} "
        f"result={result.replace(' ', '_')}",
        flush=True,
    )


def occupancy(rows: Sequence[Built]) -> dict[str, int]:
    """Die Istbesetzung je gezaehlter Zelle, in der Schreibweise des Berichts."""
    found: dict[str, int] = {}
    for row in rows:
        key = cell_of(row.part, row.language, row.format, row.doctype)
        found[key] = found.get(key, 0) + 1
    return found


def target_occupancy(languages: Sequence[str] = LANGUAGES) -> dict[str, int]:
    """Die Sollbesetzung je gezaehlter Zelle, aus sampling.json."""
    found: dict[str, int] = {}
    for job in all_jobs(languages):
        found[job.cell] = found.get(job.cell, 0) + 1
    return found


# -- die Texterkennung je Sprache und die Zellen, die ohne sie leer bleiben ------------------------


def tessdata_folders() -> tuple[Path, ...]:
    """Wo nach der Sprachdatei der Texterkennung gesucht wird, in dieser Reihenfolge."""
    named = [os.environ.get(TESSDATA_ENV), os.environ.get("TESSDATA_PREFIX"), DEFAULT_TESSDATA]
    return tuple(Path(entry) for entry in named if entry)


def missing_ocr_data(language: str) -> str:
    """Leer, wenn die Sprachdatei liegt; sonst ihr Name und wo ueberall sie nicht liegt.

    Es wird NIE auf das Modell einer anderen Sprache ausgewichen. Eine
    franzoesische Scan-Seite mit dem englischen Modell zu lesen hiesse, unsere
    Aushilfe zu messen und nicht die Sprache; die Zelle bleibt stattdessen leer
    und wird mit ihrem Grund benannt (T-04-34).
    """
    wanted = f"{OCR_LANGUAGES[speech_of(language).language]}.traineddata"
    folders = tessdata_folders()
    if any((folder / wanted).is_file() for folder in folders):
        return ""
    where = ", ".join(str(folder) for folder in folders)
    return f"{wanted} liegt in keinem der durchsuchten Verzeichnisse ({where})"


def blocked_cells(languages: Sequence[str] = LANGUAGES) -> dict[str, str]:
    """Je Zelle, die eine fehlende Voraussetzung leer laesst, der gemessene Grund dafuer."""
    found: dict[str, str] = {}
    for language in languages:
        reason = missing_ocr_data(language)
        if not reason:
            continue
        for job in jobs(language):
            if job.fmt == SCAN_FORMAT:
                found[job.cell] = reason
    return found


def cell_is_excused(cell: str, is_now: int, target: int, blocked: Mapping[str, str]) -> bool:
    """Wahr genau dann, wenn eine Zelle ihr Soll haelt oder mit einem Grund leer ist.

    Eine Zelle, die leer ist und keinen Grund nennt, ist nie entschuldigt, und eine
    halb besetzte Zelle auch dann nicht, wenn ein Grund dasteht: eine halbe Zelle
    waere eine Zahl, die wie eine Messung aussieht.
    """
    if is_now == target:
        return True
    return is_now == 0 and bool(blocked.get(cell, "").strip())


def deviations(rows: Sequence[Built], languages: Sequence[str] = LANGUAGES) -> tuple[str, ...]:
    """Jede Zelle, deren Ist nicht ihrem Soll entspricht und die keinen Grund nennt."""
    is_now, target = occupancy(rows), target_occupancy(languages)
    blocked = blocked_cells(languages)
    return tuple(
        f"{key}: ist {is_now.get(key, 0)}, soll {target.get(key, 0)}"
        for key in sorted(set(is_now) | set(target))
        if not cell_is_excused(key, is_now.get(key, 0), target.get(key, 0), blocked)
    )


def carried_rows(path: Path, built: Sequence[str]) -> list[dict[str, Any]]:
    """Die Zeilen eines fruehren Manifests, deren Sprache dieser Lauf NICHT gebaut hat.

    Eine Sprache, die dieser Lauf gebaut hat, wird nie uebernommen: ihre Zeilen
    kommen aus diesem Lauf. Eine uebernommene Zeile beschreibt weiterhin eine
    Datei auf der Platte, und der Hash-Test haelt sie gegen den Ordner; stammen
    Ordner und Zeile aus zwei Laeufen, wird er rot.
    """
    if not path.is_file():
        return []
    held = json.loads(path.read_text(encoding="utf-8"))
    return [row for row in held.get("files", []) if row.get("language") not in set(built)]


def write_manifest(rows: Sequence[Built], outdir: Path, built: Sequence[str] = LANGUAGES) -> None:
    """Das Manifest im Baum: Zahlen, Hashes und die Rechtslage, nie ein Gold-Wert."""
    carried = carried_rows(MANIFEST, built)
    files = sorted([*carried, *[_row(row) for row in rows]], key=lambda row: str(row["doc_id"]))
    per_language: dict[str, int] = {}
    structure_counts: dict[str, dict[str, int]] = {}
    for row in files:
        language = str(row["language"])
        per_language[language] = per_language.get(language, 0) + 1
        held = structure_counts.setdefault(language, {})
        held[str(row["structure_source"])] = held.get(str(row["structure_source"]), 0) + 1
    body = {
        "about": (
            "Der Testsatz von Phase 4 in drei Sprachen (Plaene 04-09 und 04-12). Die Dateien selbst "
            "liegen ausserhalb des Baums, hier stehen nur sha256, Groesse, Schicht, Quelle, Rechtslage "
            "und die ZAHL der Gold-Spannen je Kategorie und je Namensherkunft. Kein Gold-Wert steht in "
            "dieser Datei. Eine Zelle, die eine gemessene fehlende Voraussetzung leer laesst, steht mit "
            "ihrem Grund unter blocked_cells und wird nie weggelassen."
        ),
        "languages": list(LANGUAGES),
        "built_languages": [language for language in LANGUAGES if language in set(built)],
        "carried_languages": [language for language in LANGUAGES if language not in set(built)],
        "outdir_env": OUTDIR_ENV,
        "documents": len(files),
        "per_language": {language: per_language.get(language, 0) for language in LANGUAGES},
        "gold_spans": sum(int(row["gold_spans"]) for row in files),
        "blocked_cells": dict(sorted(blocked_cells(LANGUAGES).items())),
        "structure_source_counts": {
            language: dict(sorted(structure_counts.get(language, {}).items()))
            for language in LANGUAGES
            if language in structure_counts
        },
        "files": files,
    }
    temporary = MANIFEST.with_name(MANIFEST.name + ".tmp")
    temporary.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, MANIFEST)
    print(f"TESTSET-MANIFEST files={len(files)} built={','.join(built)} outdir={outdir.name}", flush=True)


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


def chosen_languages(argument: str | None) -> tuple[str, ...]:
    """Die Sprachen dieses Laufs; ohne Angabe alle drei, sonst die genannten."""
    if not argument:
        return LANGUAGES
    held = tuple(part.strip() for part in argument.split(",") if part.strip())
    unknown = [language for language in held if language not in LANGUAGES]
    if unknown or not held:
        raise Refused(f"unbekannte Sprache {unknown}, dieser Erzeuger kennt {LANGUAGES}")
    return tuple(language for language in LANGUAGES if language in held)


def main(argv: Sequence[str]) -> int:
    if len(argv) > 2:
        sys.stderr.write("usage: python -I ci/corpus/build_testset.py [outdir] [languages]\n")
        return 2
    named = argv[0] if argv else os.environ.get(OUTDIR_ENV)
    started = time.monotonic()
    try:
        languages = chosen_languages(argv[1] if len(argv) > 1 else os.environ.get(LANGUAGES_ENV))
        outdir = outside_repository(Path(named) if named else DEFAULT_OUTDIR)
        corpus = Path(os.environ.get(CORPUS_ENV) or DEFAULT_CORPUS)
        outdir.mkdir(parents=True, exist_ok=True)
        skipped = blocked_cells(languages)
        for cell, reason in sorted(skipped.items()):
            print(f"TESTSET-BLOCKED cell={cell} reason={reason.replace(' ', '_')}", flush=True)
        rows, discarded, lines = build(outdir, corpus, languages)
        spans = sum(row.gold_spans for row in rows)
        print(
            f"TESTSET-TOTAL languages={','.join(languages)} documents={len(rows)} discarded={len(discarded)} "
            f"spans={spans} zones={lines - spans} lines={lines} ms={int((time.monotonic() - started) * 1000)}",
            flush=True,
        )
        for language in languages:
            held = [row for row in rows if row.language == language]
            wanted = int(sampling()["per_language"][language])
            print(f"TESTSET-LANGUAGE language={language} documents={len(held)} target={wanted}", flush=True)
        missed = deviations(rows, languages)
        # Das Manifest wird auch dann geschrieben, wenn eine Zelle leer blieb: es ist
        # der Nachweis darueber, was wirklich entstanden ist, und die leere Zelle steht
        # mit ihrem Grund darin. Der Rueckgabewert sagt trotzdem nicht ok (Exit 3).
        write_manifest(rows, outdir, languages)
        if missed:
            sys.stderr.write("die Sollbesetzung wurde nicht gehalten:\n" + "\n".join(missed) + "\n")
            return 2
        if skipped:
            sys.stderr.write(
                "Zellen blieben wegen einer gemessenen fehlenden Voraussetzung leer:\n"
                + "\n".join(f"{cell}: {reason}" for cell, reason in sorted(skipped.items()))
                + "\n"
            )
            return 3
    except Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"der Lauf brach ab ({type(error).__name__})\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
