"""The mutation builder of the leak zoo: the marker of a class, put into a clean counterpart (plan 05-19).

Success criterion 3 of phase 5 asks that every leak class built in on purpose is found. The
zoo file of a class answers half of that; the other half is this module: it takes a file that
carries no class at all and puts exactly one leak into it. Red is the mutated file and green is
the unchanged counterpart, and every call names both, so no test can forget the green side.

The rule of ci/zoo/classes.json holds here word for word: a marker comes back in with a foreign
tool and never with the redaction code. ZIP packages are taken apart with zipfile and changed as
bytes, without an XML tree; PDF files are changed by the program qpdf over its JSON form, and
the picture layer of Z09 comes from LibreOffice through ci/zoo/build_mrc.py. Neither the product
nor any library that redacts or checks stands behind this module; it imports the standard
library and nothing else, and tests/test_zoo_mutate.py holds that as a gate.

    usage: /app/.venv/bin/python -I ci/zoo/mutate.py <zoo> <outdir>

    mutation_of(key)                  the mutation entry of a key, out of the class table
    mutate(key, counterpart, outdir)  one Mutation per slot of that entry, or Frozen
    qpdf_update(key, document_json)   the change of one PDF class as text, without any program
    run_qpdf(argv)                    one call of qpdf: a finished file or none at all
    uncovered(table)                  every key without a builder and every builder without a key

The command line builds every mutation of the table. <zoo> is the folder build_ci.py wrote its
counterparts into (files/neutral_pdf.pdf, files/neutral_odt.odt); the DOCX counterpart is the
frozen one of Word. <outdir> gets red/, green/ (the counterparts, copied unchanged, so the
folder stands on its own) and mutations.json, whose paths are relative to it. The interpreter
has to be the one with the packages of build_mrc.py, because Z09 is built through it.

The three classes made of an Acrobat revision (Z05, P2, Z20) are not mutated: qpdf writes a file
anew and removes the very revision they consist of, and no new Acrobat licence is bought
(D-05-09). mutate() answers them with Frozen and the path of the frozen file, which is an answer
of its own and never a gap.

Kind, part, target and slot of a mutation come out of the table; this module knows only HOW a
class is written. Three rules stand in the code:

    a part the counterpart lacks   is added with its content type, its relationship and the
                                   place in the text that uses it. A part nobody refers to is
                                   read by no program, and a mutation no program reads proves
                                   nothing about a checker (T-05-68).
    everything else                stays the counterpart byte for byte.
    whatever cannot be wired       is refused, with the key in front. A builder that guesses
                                   gives a file nobody can judge.

The picture of Z07 and the layout parts of the SmartArt of Z11 are taken out of the frozen class
files Word wrote (ci/zoo/files). The picture is the one part whose canary stands in pixels, and
a drawing routine of our own would be measured by nobody; the layout parts are 40 KB of Word's
own markup without a canary, and a part that carries one is refused.

No message carries a marker: it names the key, the slot and the fingerprint (T-04-04). This
module does not prove its own work. That is the job of the channel of the class in
ci/zoo/proof.py, asked by the tests before the checker sees the file.

Lines of the command line, exit 2 for a refusal and 0 otherwise:

    ZOO-MUTATE key=<key> slot=<slot> bytes=<n> fingerprint=<16 hex characters>
    ZOO-MUTATE key=<key> frozen=<path>
    ZOO-MUTATE-TOTAL mutations=<n> frozen=<n>
"""

import base64
import hashlib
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
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

__all__ = [
    "BUILT",
    "FROZEN",
    "PAINTED",
    "Frozen",
    "Mutation",
    "Refused",
    "fingerprint",
    "main",
    "mutate",
    "mutation_of",
    "qpdf_update",
    "run_qpdf",
    "uncovered",
]

HERE: Final = Path(__file__).resolve().parent
CLASSES: Final = HERE / "classes.json"
FROZEN_FILES: Final = HERE / "files"
# The fingerprint of tests/index_markers.py, value for value: the two halves of the repository
# name a marker the same way. The test holds the two equal.
FINGERPRINT_CHARS: Final = 16
# What a marker may be made of. Every recipe writes it into markup as it stands, so a value that
# would need escaping is refused instead of escaped in one place and forgotten in another.
PLAIN: Final = re.compile(r"[A-Z0-9]+")
# A new member carries a fixed time, so two builds give the same bytes.
NEW_MEMBER_TIME: Final = (1980, 1, 1, 0, 0, 0)


class Refused(Exception):
    """No mutation comes out of this call: the reason names a key and never a marker."""


@dataclass(frozen=True)
class Mutation:
    """One mutated file and the counterpart it came from."""

    key: str
    slot: str
    red: Path
    green: Path
    fingerprint: str


@dataclass(frozen=True)
class Frozen:
    """A class that is never mutated: the frozen file of the zoo stands for it (D-05-09)."""

    key: str
    slots: tuple[str, ...]
    file: Path


def fingerprint(value: str) -> str:
    """The name of a marker in any output of this module."""
    return hashlib.sha256(value.encode()).hexdigest()[:FINGERPRINT_CHARS]


# -- the class table --------------------------------------------------------------------------


def table_of(path: Path = CLASSES) -> dict[str, dict[str, Any]]:
    """The entries of the class table by key, in the order of the file."""
    content = json.loads(path.read_text(encoding="utf-8"))
    return {str(entry["key"]): entry for entry in content["entries"]}


def entry_of(key: str, table: Mapping[str, Mapping[str, Any]] | None = None) -> Mapping[str, Any]:
    entry = (table_of() if table is None else table).get(key)
    if entry is None:
        raise Refused(f"{key}: the table names no such key")
    return entry


def mutation_of(key: str, table: Mapping[str, Mapping[str, Any]] | None = None) -> Mapping[str, Any]:
    """The mutation entry of a key: kind, tool, part or target, and the slots it puts in."""
    mutation = entry_of(key, table).get("mutation")
    if not mutation:
        raise Refused(f"{key}: the entry carries no mutation, it is a counterpart itself")
    return mutation


def marker_of(key: str, slot: str, table: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    value = str(entry_of(key, table)["markers"][slot])
    if not PLAIN.fullmatch(value):
        raise Refused(f"{key}: the marker of the slot {slot} holds characters no recipe may write unescaped")
    return value


# -- a package as bytes -----------------------------------------------------------------------

CONTENT_TYPES: Final = "[Content_Types].xml"
DOCUMENT: Final = "word/document.xml"
OFFICE_REL: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CUSTOM_XML: Final = "http://schemas.openxmlformats.org/officeDocument/2006/customXml"
XML_HEAD: Final = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


class Package:
    """The members of a ZIP package in their order, changed as bytes and written back in it."""

    def __init__(self, path: Path) -> None:
        with zipfile.ZipFile(path) as archive:
            self.infos = archive.infolist()
            self.parts = {info.filename: archive.read(info) for info in self.infos}

    def part(self, name: str) -> bytes:
        if name not in self.parts:
            raise Refused(f"the counterpart carries no {name}")
        return self.parts[name]

    def add(self, name: str, data: bytes) -> None:
        """A member the counterpart does not have; one it has is no place for a guess."""
        if name in self.parts:
            raise Refused(f"the counterpart carries {name} already, so it is no clean counterpart for this class")
        info = zipfile.ZipInfo(name, NEW_MEMBER_TIME)
        info.compress_type = zipfile.ZIP_DEFLATED
        self.infos.append(info)
        self.parts[name] = data

    def insert(self, name: str, anchor: bytes, piece: bytes, *, behind: bool = False) -> None:
        """Put a piece in front of the last anchor of a part, or right behind it."""
        data = self.part(name)
        at = data.rfind(anchor)
        if at < 0:
            raise Refused(f"{name} carries no {anchor.decode()}, so this class has no place in it")
        at += len(anchor) if behind else 0
        self.parts[name] = data[:at] + piece + data[at:]

    def write(self, path: Path) -> None:
        with zipfile.ZipFile(path, "w") as archive:
            for info in self.infos:
                archive.writestr(info, self.parts[info.filename])

    # What the package format asks for beside the bytes of a part.

    def declare(self, name: str, content_type: str) -> None:
        """The content type of one part."""
        piece = f'<Override PartName="/{name}" ContentType="{content_type}"/>'
        self.insert(CONTENT_TYPES, b"</Types>", piece.encode())

    def relate(self, relation: str, target: str) -> str:
        """A relationship of the document part; the id it got is what the text may name."""
        rels = "word/_rels/document.xml.rels"
        taken = {int(number) for number in re.findall(rb'\bId="rId(\d+)"', self.part(rels))}
        name = f"rId{max(taken, default=0) + 1}"
        self.insert(
            rels, b"</Relationships>", f'<Relationship Id="{name}" Type="{relation}" Target="{target}"/>'.encode()
        )
        return name

    def attach(self, name: str, data: bytes, content_type: str, relation: str) -> str:
        """A new part of the document: the bytes, what they are, and the way to them."""
        self.add(name, data)
        self.declare(name, content_type)
        folder, _, rest = name.partition("/")
        return self.relate(relation, rest if folder == "word" else f"../{name}")


# -- the text of a Word document --------------------------------------------------------------

W: Final = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
WP: Final = 'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
A: Final = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
R: Final = f'xmlns:r="{OFFICE_REL}"'
WORD_TYPE: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml"
DRAWING_TYPE: Final = "application/vnd.openxmlformats-officedocument.drawingml"
DRAWING_URI: Final = "http://schemas.openxmlformats.org/drawingml/2006"
# The number a drawing of this module carries; Word asks for one per document and no more.
DRAWING_ID: Final = 90519
# What the page shows where a class hides its canary somewhere else.
SHOWN: Final = "Ohne besonderen Vermerk"


def paragraph(inner: str) -> str:
    return f"<w:p>{inner}</w:p>"


def run_of(text: str) -> str:
    return f"<w:r><w:t>{text}</w:t></w:r>"


def append(package: Package, piece: str) -> None:
    """One paragraph at the end of the body, in front of the properties of its last section."""
    package.insert(DOCUMENT, b"<w:sectPr", piece.encode())


def drawing(size: tuple[int, int], uri: str, inner: str) -> str:
    """A paragraph with one inline drawing; every namespace it needs stands on the element itself."""
    wide, high = size
    return paragraph(
        f'<w:r><w:drawing><wp:inline {WP} distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{wide}" cy="{high}"/><wp:docPr id="{DRAWING_ID}" name="Grafik {DRAWING_ID}"/>'
        f'<a:graphic {A}><a:graphicData uri="{uri}">{inner}</a:graphicData></a:graphic>'
        "</wp:inline></w:drawing></w:r>"
    )


def borrowed(file: str, member: str) -> bytes:
    """A part of a frozen class file, taken over as Word wrote it; one with a canary is refused."""
    canary = json.loads(CLASSES.read_text(encoding="utf-8"))["canary"].encode()
    with zipfile.ZipFile(FROZEN_FILES / file) as archive:
        data = archive.read(member)
    if canary in data:
        raise Refused(f"{member} of {file} carries a canary of its own and cannot be borrowed")
    return data


# -- the recipes of the ZIP kinds: one per class, the part comes from the table ----------------


def cropped_image(package: Package, member: str, value: str) -> None:
    """Z07: a picture whose canary line lies wholly in the part Word cuts away.

    The canary is in the pixels of the picture Word stored, so value is not written anywhere;
    the picture channel says whether the picture carries it. The crop is the one Word chose for
    that very picture (docx_cropped_image.docx, plan 04-37): 45 percent from below, and the
    shown size fits what is left.
    """
    del value
    data = borrowed("docx_cropped_image.docx", member)
    name = package.attach(member, data, "image/png", f"{OFFICE_REL}/image")
    size = (5760720, 950310)
    append(
        package,
        drawing(
            size,
            f"{DRAWING_URI}/picture",
            f'<pic:pic xmlns:pic="{DRAWING_URI}/picture"><pic:nvPicPr><pic:cNvPr id="{DRAWING_ID}" name=""/>'
            f'<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip {R} r:embed="{name}"/><a:srcRect b="45000"/>'
            '<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
            f'<a:ext cx="{size[0]}" cy="{size[1]}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            "</pic:spPr></pic:pic>",
        ),
    )


def textbox_fallback(package: Package, member: str, value: str) -> None:
    """Z10: a text box whose old form (mc:Fallback) says something else than its new one (mc:Choice).

    A program that knows wps shows the choice and never the fallback, so the canary is on no
    page of a current program and still in the file.
    """
    word2010 = "http://schemas.microsoft.com/office/word/2010"
    piece = paragraph(
        '<w:r><mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        f'<mc:Choice xmlns:wps="{word2010}/wordprocessingShape" Requires="wps"><w:drawing>'
        f'<wp:inline {WP} distT="0" distB="0" distL="0" distR="0"><wp:extent cx="4064000" cy="508000"/>'
        f'<wp:docPr id="{DRAWING_ID}" name="Textfeld {DRAWING_ID}"/><a:graphic {A}>'
        f'<a:graphicData uri="{word2010}/wordprocessingShape"><wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr>'
        '<a:xfrm><a:off x="0" y="0"/><a:ext cx="4064000" cy="508000"/></a:xfrm><a:prstGeom prst="rect">'
        f"<a:avLst/></a:prstGeom></wps:spPr><wps:txbx><w:txbxContent>{paragraph(run_of(SHOWN))}</w:txbxContent>"
        "</wps:txbx><wps:bodyPr/></wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice>"
        '<mc:Fallback><w:pict><v:rect xmlns:v="urn:schemas-microsoft-com:vml" style="width:320pt;height:40pt">'
        f"<v:textbox><w:txbxContent>{paragraph(run_of(value))}</w:txbxContent></v:textbox></v:rect></w:pict>"
        "</mc:Fallback></mc:AlternateContent></w:r>"
    )
    package.insert(member, b"<w:sectPr", piece.encode())


def smartart(package: Package, member: str, value: str) -> None:
    """Z11: a SmartArt with one node, its text is the canary, and no drawing of it is stored.

    Word stores a second copy of the text in drawing1.xml; the mutation carries the data part
    alone, so a checker that reads only the drawing misses it.
    """
    identity = [f"{{0519{number:04d}-0000-4000-8000-000000000000}}" for number in range(1, 11)]
    root, node, parent, sibling, page, box, link, *shown = identity
    art = "urn:microsoft.com/office/officeart/2005/8"
    empty = '<dgm:spPr/><dgm:t><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="de-DE"/></a:p></dgm:t>'
    # Word lays the diagram out anew and needs none of the presentation points; LibreOffice
    # draws nothing without them (measured 30.12.2026 with 26.2.4.2).
    ways = "".join(
        f'<dgm:cxn modelId="{own}" type="{kind}" srcId="{start}" destId="{end}" srcOrd="0" destOrd="0"'
        f' presId="{art}/layout/default"/>'
        for own, (kind, start, end) in zip(
            shown, (("presOf", root, page), ("presOf", node, box), ("presParOf", page, box)), strict=True
        )
    )
    data = (
        f'<dgm:dataModel xmlns:dgm="{DRAWING_URI}/diagram" {A}><dgm:ptLst>'
        f'<dgm:pt modelId="{root}" type="doc"><dgm:prSet loTypeId="{art}/layout/default" loCatId="list"'
        f' qsTypeId="{art}/quickstyle/simple1" qsCatId="simple" csTypeId="{art}/colors/accent1_2"'
        f' csCatId="accent1"/>{empty}</dgm:pt>'
        f'<dgm:pt modelId="{node}"><dgm:prSet/><dgm:spPr/><dgm:t><a:bodyPr/><a:lstStyle/><a:p><a:r>'
        f'<a:rPr lang="de-DE"/><a:t>{value}</a:t></a:r></a:p></dgm:t></dgm:pt>'
        f'<dgm:pt modelId="{parent}" type="parTrans" cxnId="{link}"><dgm:prSet/>{empty}</dgm:pt>'
        f'<dgm:pt modelId="{sibling}" type="sibTrans" cxnId="{link}"><dgm:prSet/>{empty}</dgm:pt>'
        f'<dgm:pt modelId="{page}" type="pres"><dgm:prSet presAssocID="{root}" presName="diagram"'
        ' presStyleCnt="0"/><dgm:spPr/></dgm:pt>'
        f'<dgm:pt modelId="{box}" type="pres"><dgm:prSet presAssocID="{node}" presName="node"'
        ' presStyleLbl="node1" presStyleIdx="0" presStyleCnt="1"/><dgm:spPr/></dgm:pt></dgm:ptLst>'
        f'<dgm:cxnLst><dgm:cxn modelId="{link}" srcId="{root}" destId="{node}" srcOrd="0" destOrd="0"'
        f' parTransId="{parent}" sibTransId="{sibling}"/>{ways}</dgm:cxnLst><dgm:bg/><dgm:whole/></dgm:dataModel>'
    )
    names = [
        package.attach(member, XML_HEAD + data.encode(), f"{DRAWING_TYPE}.diagramData+xml", f"{OFFICE_REL}/diagramData")
    ]
    for part, kind, relation in (
        ("layout1", "diagramLayout", "diagramLayout"),
        ("quickStyle1", "diagramStyle", "diagramQuickStyle"),
        ("colors1", "diagramColors", "diagramColors"),
    ):
        name = f"word/diagrams/{part}.xml"
        taken = borrowed("docx_smartart.docx", name)
        names.append(package.attach(name, taken, f"{DRAWING_TYPE}.{kind}+xml", f"{OFFICE_REL}/{relation}"))
    data_id, layout_id, style_id, colour_id = names
    append(
        package,
        drawing(
            (4064000, 2794000),
            f"{DRAWING_URI}/diagram",
            f'<dgm:relIds xmlns:dgm="{DRAWING_URI}/diagram" {R} r:dm="{data_id}" r:lo="{layout_id}"'
            f' r:qs="{style_id}" r:cs="{colour_id}"/>',
        ),
    )


def chart_cache(package: Package, member: str, value: str) -> None:
    """Z12: a bar chart whose first category is the canary, held in the cache of the chart part.

    There is no embedded workbook: Word draws the chart out of the cache alone, and a second
    place with the same value would hide a checker that reads only one of the two.
    """

    def cached(kind: str, values: tuple[str, ...], head: str = "") -> str:
        points = "".join(f'<c:pt idx="{number}"><c:v>{one}</c:v></c:pt>' for number, one in enumerate(values))
        return f'<c:{kind}>{head}<c:ptCount val="{len(values)}"/>{points}</c:{kind}>'

    axis = (
        '<c:axId val="{own}"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
        '<c:axPos val="{side}"/><c:majorTickMark val="out"/><c:minorTickMark val="none"/>'
        '<c:tickLblPos val="nextTo"/><c:crossAx val="{other}"/><c:crosses val="autoZero"/>'
    )
    data = (
        f'<c:chartSpace xmlns:c="{DRAWING_URI}/chart" {A} {R}><c:chart><c:autoTitleDeleted val="1"/>'
        '<c:plotArea><c:layout/><c:barChart><c:barDir val="col"/><c:grouping val="clustered"/>'
        '<c:varyColors val="0"/><c:ser><c:idx val="0"/><c:order val="0"/><c:tx><c:strRef><c:f>Tabelle1!$B$1</c:f>'
        f'{cached("strCache", ("Anzahl",))}</c:strRef></c:tx><c:invertIfNegative val="0"/>'
        f"<c:cat><c:strRef><c:f>Tabelle1!$A$2:$A$3</c:f>{cached('strCache', (value, 'Zweite Rubrik'))}"
        "</c:strRef></c:cat><c:val><c:numRef><c:f>Tabelle1!$B$2:$B$3</c:f>"
        f"{cached('numCache', ('4', '2'), '<c:formatCode>General</c:formatCode>')}</c:numRef></c:val></c:ser>"
        '<c:gapWidth val="150"/><c:axId val="51901"/><c:axId val="51902"/></c:barChart>'
        f"<c:catAx>{axis.format(own=51901, other=51902, side='b')}</c:catAx>"
        f"<c:valAx>{axis.format(own=51902, other=51901, side='l')}</c:valAx></c:plotArea>"
        '<c:plotVisOnly val="1"/></c:chart></c:chartSpace>'
    )
    name = package.attach(member, XML_HEAD + data.encode(), f"{DRAWING_TYPE}.chart+xml", f"{OFFICE_REL}/chart")
    append(
        package,
        drawing(
            (4064000, 2794000),
            f"{DRAWING_URI}/chart",
            f'<c:chart xmlns:c="{DRAWING_URI}/chart" {R} r:id="{name}"/>',
        ),
    )


def data_binding(package: Package, member: str, value: str) -> None:
    """Z13: a content control bound to a custom XML part; the part carries the canary, the page does not.

    The stored text of the control is another word. A program that honours the binding shows the
    canary as soon as it opens the file, which is what makes this a leak.
    """
    space = "urn:pii-zoo:z13"
    store = "{05190013-0000-4000-8000-000000000000}"
    properties = member.replace("item1.xml", "itemProps1.xml")
    package.attach(
        member,
        f'<zoo xmlns="{space}"><leak>{value}</leak></zoo>'.encode(),
        "application/xml",
        f"{OFFICE_REL}/customXml",
    )
    package.add(
        properties,
        XML_HEAD
        + f'<ds:datastoreItem xmlns:ds="{CUSTOM_XML}" ds:itemID="{store}">'.encode()
        + f'<ds:schemaRefs><ds:schemaRef ds:uri="{space}"/></ds:schemaRefs></ds:datastoreItem>'.encode(),
    )
    package.declare(properties, "application/vnd.openxmlformats-officedocument.customXmlProperties+xml")
    package.add(
        member.replace("item1.xml", "_rels/item1.xml.rels"),
        XML_HEAD
        + b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + f'<Relationship Id="rId1" Type="{OFFICE_REL}/customXmlProps" Target="itemProps1.xml"/>'.encode()
        + b"</Relationships>",
    )
    append(
        package,
        paragraph(
            f'<w:sdt><w:sdtPr><w:id w:val="{DRAWING_ID}"/><w:dataBinding'
            f' w:prefixMappings="xmlns:z=\'{space}\'" w:xpath="/z:zoo[1]/z:leak[1]"'
            f' w:storeItemID="{store}"/><w:text/></w:sdtPr><w:sdtContent>{run_of(SHOWN)}</w:sdtContent></w:sdt>'
        ),
    )


def glossary(package: Package, member: str, value: str) -> None:
    """Z14: an AutoText entry in the glossary document, a part no page ever shows."""
    data = (
        f"<w:glossaryDocument {W}><w:docParts><w:docPart><w:docPartPr>"
        '<w:name w:val="Baustein"/><w:category><w:name w:val="Allgemein"/><w:gallery w:val="autoTxt"/></w:category>'
        '<w:types><w:type w:val="autoExp"/></w:types><w:behaviors><w:behavior w:val="content"/></w:behaviors>'
        '<w:guid w:val="{05190014-0000-4000-8000-000000000000}"/></w:docPartPr>'
        f"<w:docPartBody>{paragraph(run_of(value))}</w:docPartBody></w:docPart></w:docParts></w:glossaryDocument>"
    )
    package.attach(
        member, XML_HEAD + data.encode(), f"{WORD_TYPE}.document.glossary+xml", f"{OFFICE_REL}/glossaryDocument"
    )


def header_variant(package: Package, member: str, value: str) -> None:
    """Z15: a header for even pages only, switched on in the settings; page one does not show it."""
    data = f"<w:hdr {W}>{paragraph(run_of(value))}</w:hdr>"
    name = package.attach(member, XML_HEAD + data.encode(), f"{WORD_TYPE}.header+xml", f"{OFFICE_REL}/header")
    # The schema wants the switch in front of both; Word writes the first, LibreOffice only the second.
    settings = "word/settings.xml"
    spacing = b"<w:characterSpacingControl"
    behind = spacing if spacing in package.part(settings) else b"<w:compat>"
    package.insert(settings, behind, b"<w:evenAndOddHeaders/>")
    body = package.part(DOCUMENT)
    opening = body[body.rfind(b"<w:sectPr") :].partition(b">")[0] + b">"
    if not opening.startswith(b"<w:sectPr") or opening.endswith(b"/>"):
        raise Refused(f"{DOCUMENT} carries no section a header could belong to")
    reference = f'<w:headerReference {R} w:type="even" r:id="{name}"/>'
    package.insert(DOCUMENT, opening, reference.encode(), behind=True)


CREATOR: Final = re.compile(rb"<dc:creator(?:\s[^>]*)?(?:/>|>[^<]*</dc:creator>)")
DC: Final = "http://purl.org/dc/elements/1.1/"


def creator_of(anchor: bytes) -> Callable[[Package, str, str], None]:
    """Z17: the author field of the metadata part, replaced where it stands and added where it does not."""

    def write(package: Package, member: str, value: str) -> None:
        data = package.part(member)
        field = f'<dc:creator xmlns:dc="{DC}">{value}</dc:creator>'.encode()
        if CREATOR.search(data):
            package.parts[member] = CREATOR.sub(field, data, count=1)
        else:
            package.insert(member, anchor, field)

    return write


def conditional_text(package: Package, member: str, value: str) -> None:
    """Z16: a condition that is always true, with the canary in the branch that is never shown."""
    piece = (
        '<text:p xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
        '<text:conditional-text xmlns:ooow="http://openoffice.org/2004/writer" text:condition="ooow:1==1"'
        f' text:string-value-if-true="{SHOWN}" text:string-value-if-false="{value}">{SHOWN}</text:conditional-text>'
        "</text:p>"
    )
    package.insert(member, b"</office:text>", piece.encode())


# -- a PDF as the JSON form of qpdf -----------------------------------------------------------

QPDF: Final = "qpdf"
# Everything but the stream data, which no recipe looks at: 2 is the form qpdf writes since 11.
QPDF_READ: Final = ("--json-output", "--json-stream-data=none", "--decode-level=none")
QPDF_JSON: Final = 2
QPDF_TIMEOUT_S: Final = 600.0
REFERENCE: Final = re.compile(r"\d+ \d+ R")
# The four structure variants of Z18: the switches of ci/zoo/build_ci.py, written out here because
# this module loads no other one. The test holds the two tables equal.
VARIANTS: Final[dict[str, tuple[str, ...]]] = {
    "pdf_struct_plain": ("--object-streams=disable", "--compress-streams=n"),
    "pdf_struct_objstm": ("--object-streams=generate", "--compress-streams=y"),
    "pdf_struct_linear": ("--linearize",),
    "pdf_struct_encrypted": ("--encrypt", "--user-password=", "--owner-password=zoo", "--bits=256", "--"),
}


class Document:
    """The objects of one PDF as qpdf names them, and the changes a recipe makes to them.

    qpdf replaces an object as a whole when an update names it, so a change here is always a
    copy of the old value with something added. Nothing is ever taken out of the counterpart.
    """

    def __init__(self, text: str) -> None:
        try:
            head, objects = json.loads(text)["qpdf"]
            version = head["jsonversion"]
            numbers = [int(name.removeprefix("obj:").split()[0]) for name in objects if name != "trailer"]
            self.root = str(objects["trailer"]["value"]["/Root"])
        except (ValueError, KeyError, TypeError) as reason:
            raise Refused("qpdf gave no JSON of a document") from reason
        if version != QPDF_JSON:
            raise Refused(f"qpdf wrote its JSON in the form {version}, this builder reads {QPDF_JSON}")
        self.objects: dict[str, Any] = objects
        self.changes: dict[str, Any] = {}
        self.free = max(numbers, default=0) + 1

    def entry(self, reference: str) -> dict[str, Any]:
        name = f"obj:{reference}"
        return self.changes.get(name) or self.objects.get(name) or {"value": None}

    def value(self, said: Any) -> Any:
        """A value with the reference it may be taken off; a stream has none and comes back as None."""
        while isinstance(said, str) and REFERENCE.fullmatch(said):
            said = self.entry(said).get("value")
        return said

    def put(self, reference: str, value: Any) -> None:
        self.changes[f"obj:{reference}"] = {"value": value}

    def add(self, value: Any) -> str:
        reference = f"{self.free} 0 R"
        self.free += 1
        self.put(reference, value)
        return reference

    def stream(self, content: str, entries: Mapping[str, Any] | None = None) -> str:
        reference = self.add(None)
        data = base64.b64encode(content.encode("ascii")).decode()
        self.changes[f"obj:{reference}"] = {"stream": {"dict": dict(entries or {}), "data": data}}
        return reference

    def catalog(self, more: Mapping[str, Any]) -> None:
        """The catalog with further entries."""
        self.put(self.root, {**self.value(self.root), **more})

    def pages(self) -> Iterator[str]:
        """The page objects in the order of the document; every node once, so a ring ends the walk."""
        waiting = [self.value(self.root).get("/Pages")]
        seen: set[str] = set()
        while waiting:
            reference = waiting.pop()
            node = self.value(reference)
            if not isinstance(node, dict) or not isinstance(reference, str) or reference in seen:
                continue
            seen.add(reference)
            if "/Kids" in node:
                waiting.extend(reversed(self.value(node["/Kids"]) or []))
            else:
                yield reference

    def inherited(self, page: Mapping[str, Any], name: str) -> Any:
        """An entry of a page or of the nearest node above it (ISO 32000-1, 7.7.3.4)."""
        node: Any = page
        for _ in range(64):
            if not isinstance(node, Mapping) or name in node:
                break
            node = self.value(node.get("/Parent"))
        return self.value(node.get(name)) if isinstance(node, Mapping) else None

    def first_page(self) -> str:
        for page in self.pages():
            return page
        raise Refused("the counterpart has no page")

    def corner(self, page: str) -> tuple[float, float, float]:
        """Left, bottom and top of a page."""
        box = self.inherited(self.value(page), "/MediaBox")
        if not isinstance(box, list) or len(box) != 4:
            raise Refused("the counterpart has a page without a size")
        return float(box[0]), float(box[1]), float(box[3])

    def paint(self, reference: str, content: str, **resources: Mapping[str, Any]) -> None:
        """Content behind everything a page paints already, in a graphics state of its own.

        What the counterpart paints is put between q and Q, so nothing it leaves behind moves
        or colours the new content; its streams stay the objects they are.
        """
        page = dict(self.value(reference))
        old = page.get("/Contents")
        listed = self.value(old)
        before = listed if isinstance(listed, list) else [old] if old else []
        page["/Contents"] = [self.stream("q\n"), *before, self.stream(f"\nQ\n{content}\n")]
        wanted = dict(self.inherited(page, "/Resources") or {})
        for name, more in resources.items():
            wanted[f"/{name}"] = {**(self.value(wanted.get(f"/{name}")) or {}), **more}
        page["/Resources"] = wanted
        self.put(reference, page)

    def update(self) -> str:
        """The text of --update-from-json: the head it wants and the changed objects, nothing else."""
        return json.dumps({"qpdf": [{"jsonversion": QPDF_JSON}, self.changes]}, indent=1)


# -- the recipes of the PDF kinds -------------------------------------------------------------

# What the page shows where Z02 says the canary in the entry /ActualText, and no word of any
# counterpart: a reader of the glyphs finds this one and a reader of the entry finds the other.
PAINTED: Final = "Sonnenblume"
SIZE: Final = 11
LEFT: Final = 56
# Two lines at the foot of the page, below the text of every counterpart.
UPPER: Final = 60
LOWER: Final = 40
# The width of every character of Courier in parts of the font size.
MONO: Final = 0.6
# Neither font is embedded: the reader takes one of its own, which is the font replacement of Z08.
SANS: Final = {
    "/Type": "/Font",
    "/Subtype": "/Type1",
    "/BaseFont": "/Helvetica",
    "/Encoding": {
        "/Type": "/Encoding",
        "/BaseEncoding": "/WinAnsiEncoding",
        # The two ligatures of the standard fonts; the encoding itself has no place for them.
        "/Differences": [1, "/fi", "/fl"],
    },
}
COURIER: Final = {**SANS, "/BaseFont": "/Courier", "/Encoding": "/WinAnsiEncoding"}


def line(x: float, y: float, text: str, font: str = "ZooSans") -> str:
    return f"BT /{font} {SIZE} Tf {x:g} {y:g} Td ({text}) Tj ET"


def fonts(document: Document) -> dict[str, str]:
    return {"/ZooSans": document.add(SANS), "/ZooMono": document.add(COURIER)}


def marked_line(document: Document, value: str) -> tuple[str, str, tuple[float, float, float, float]]:
    """The canary on a line of its own: the page, the content, and the rectangle over the canary."""
    page = document.first_page()
    left, bottom, _ = document.corner(page)
    x, y = left + LEFT, bottom + LOWER
    content = (
        f"{line(x, bottom + UPPER, 'Das Zeichen dieses Vorgangs steht darunter.')}\n{line(x, y, value, 'ZooMono')}"
    )
    return page, content, (x - 2, y - 4, x + MONO * SIZE * len(value) + 2, y + SIZE)


def actual_text(document: Document, value: str) -> None:
    """Z02: a span that paints one word and says another one in its entry /ActualText (AR-04-04)."""
    page = document.first_page()
    left, bottom, _ = document.corner(page)
    document.paint(
        page,
        f"BT /ZooSans {SIZE} Tf {left + LEFT:g} {bottom + LOWER:g} Td (Das Kennwort lautet ) Tj\n"
        f"/Span <</ActualText ({value})>> BDC\n({PAINTED}) Tj\nEMC\n( in diesem Vorgang.) Tj ET",
        Font=fonts(document),
    )


def shared_header(document: Document, value: str) -> None:
    """Z06: one form with the letterhead, painted by three pages; the pages that lack are added."""
    letters = fonts(document)
    form = document.stream(
        line(0, 4, f"Amt fuer Bauaufsicht {value}"),
        {
            "/Type": "/XObject",
            "/Subtype": "/Form",
            "/BBox": [0, 0, 480, 20],
            "/Resources": {"/Font": letters},
        },
    )
    pages = list(document.pages())
    if not pages:
        raise Refused("the counterpart has no page")
    top = document.value(document.root)["/Pages"]
    size = document.inherited(document.value(pages[0]), "/MediaBox")
    added = [
        document.add({"/Type": "/Page", "/Parent": top, "/MediaBox": size, "/Resources": {}})
        for _ in range(len(pages), 3)
    ]
    node = document.value(top)
    kids = [*document.value(node["/Kids"]), *added]
    document.put(top, {**node, "/Kids": kids, "/Count": len(pages) + len(added)})
    for number, page in enumerate([*pages, *added], start=1):
        left, bottom, upper = document.corner(page)
        text = line(left + LEFT, bottom + LOWER, f"Blatt {number} des Vermerks")
        document.paint(
            page,
            f"q 1 0 0 1 {left + LEFT:g} {upper - 30:g} cm /ZooHead Do Q\n{text}",
            Font=letters,
            XObject={"/ZooHead": form},
        )


def rare_glyphs(document: Document, value: str) -> None:
    """Z08: ligatures, a soft hyphen and no-break spaces around the canary, which stands in another font."""
    page = document.first_page()
    left, bottom, _ = document.corner(page)
    document.paint(
        page,
        f"BT /ZooSans {SIZE} Tf {left + LEFT:g} {bottom + LOWER:g} Td (P\\001f\\001ge Auf\\255sicht:\\240) Tj\n"
        f"/ZooMono {SIZE} Tf ({value}) Tj\n/ZooSans {SIZE} Tf (\\240ist das Zeichen.) Tj ET",
        Font=fonts(document),
    )


def structure_text(document: Document, value: str) -> None:
    """Z18: the canary on the page and as the name of a destination, as ci/zoo/build_ci.py does it.

    The page text stands in a stream of its own; the name is a string in an ordinary object, and
    that is what qpdf moves into a compressed object stream or encrypts. The switches of
    VARIANTS are the only difference between the four files.
    """
    page, content, _ = marked_line(document, value)
    document.paint(page, content, Font=fonts(document))
    name_tree(document, value)


def overlay(document: Document, value: str) -> None:
    """P1: a black bar painted over the canary, and the text is still there."""
    page, content, (x, y, right, top) = marked_line(document, value)
    document.paint(page, f"{content}\n0 g {x:g} {y:g} {right - x:g} {top - y:g} re f", Font=fonts(document))


def redact_mark(document: Document, value: str) -> None:
    """Z19: the mark Acrobat sets for a redaction, over the canary and never applied."""
    page, content, (x, y, right, top) = marked_line(document, value)
    document.paint(page, content, Font=fonts(document))
    mark = document.add(
        {
            "/Type": "/Annot",
            "/Subtype": "/Redact",
            "/Rect": [x, y, right, top],
            "/QuadPoints": [x, top, right, top, x, y, right, y],
            "/IC": [0, 0, 0],
            "/F": 4,
            "/P": page,
        }
    )
    said = document.value(page)
    document.put(page, {**said, "/Annots": [*(document.value(said.get("/Annots")) or []), mark]})


def alternative_text(document: Document, value: str) -> None:
    """Z01: a figure in the structure tree whose alternative text is the canary."""
    catalog = document.value(document.root)
    tree = catalog.get("/StructTreeRoot")
    known = isinstance(tree, str)
    root = tree if known else document.add(tree)
    node = document.value(root) or {"/Type": "/StructTreeRoot"}
    kids = document.value(node.get("/K"))
    before = kids if isinstance(kids, list) else [node["/K"]] if kids is not None else []
    figure = document.add(
        {"/Type": "/StructElem", "/S": "/Figure", "/P": root, "/Pg": document.first_page(), "/Alt": f"u:{value}"}
    )
    document.put(root, {**node, "/K": [*before, figure]})
    if not known:
        document.catalog({"/StructTreeRoot": root, "/MarkInfo": {"/Marked": True}})


def page_labels(document: Document, value: str) -> None:
    """Z03: a number tree of page labels whose prefix is the canary."""
    document.catalog({"/PageLabels": {"/Nums": [0, {"/S": "/r", "/P": f"u:{value}"}]}})


def destination(document: Document) -> list[Any]:
    return [document.first_page(), "/XYZ", None, None, None]


def name_tree(document: Document, value: str) -> None:
    """Z04: a named destination in the name tree of the catalog (PDF 1.2)."""
    names = document.value(document.value(document.root).get("/Names")) or {}
    if "/Dests" in names:
        raise Refused("the counterpart carries a name tree of destinations already, so its order would be a guess")
    tree = document.add({"/Names": [f"u:{value}", destination(document)]})
    document.catalog({"/Names": {**names, "/Dests": tree}})


def catalog_dests(document: Document, value: str) -> None:
    """Z21: a named destination in the dictionary /Dests of the catalog (PDF 1.1)."""
    before = document.value(document.value(document.root).get("/Dests")) or {}
    document.catalog({"/Dests": document.add({**before, f"/{value}": destination(document)})})


# -- running the foreign programs -------------------------------------------------------------

Runner = Callable[[Sequence[str], float], str]


def run_group(argv: Sequence[str], timeout_s: float) -> str:
    """Run argv in its own process group: ok, timeout (group killed) or exit <code>."""
    try:
        process = subprocess.Popen(  # noqa: S603 - a fixed command, the paths come from this script
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except FileNotFoundError:
        raise Refused(f"{Path(argv[0]).name} is not installed, so this class is not built here") from None
    try:
        code = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_group(process)
        process.wait()
        return "timeout"
    finally:
        kill_group(process)
    return "ok" if code == 0 else f"exit {code}"


def kill_group(process: "subprocess.Popen[bytes]") -> None:
    """Whatever the program left in its group goes with it (the pattern of ci/convert_corpus.py)."""
    if sys.platform == "win32":
        process.kill()
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def run_qpdf(argv: Sequence[str], run: Runner = run_group) -> None:
    """One call of qpdf whose last word is the file it writes: that file is finished or not there.

    qpdf writes into a folder of its own and the result is moved, so a run that failed, hung or
    warned (exit 3) leaves nothing a later step could take for a mutation.
    """
    target = Path(argv[-1])
    with tempfile.TemporaryDirectory(prefix=".qpdf-", dir=target.parent) as work:
        made = Path(work) / target.name
        said = run([QPDF, *argv[:-1], str(made)], QPDF_TIMEOUT_S)
        if said != "ok":
            raise Refused(f"{QPDF} ended with {said}")
        if not made.is_file():
            raise Refused(f"{QPDF} wrote no file")
        made.replace(target)


# -- the four kinds ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Recipe:
    """How one class is written, and for which kind and target of the table that holds."""

    kind: str
    write: Callable[..., None]
    target: str = ""

    @property
    def asked(self) -> str:
        return f"{self.kind} {self.target}".strip()


def asked_by(mutation: Mapping[str, Any]) -> str:
    return f"{mutation['kind']} {mutation.get('target', '')}".strip()


@dataclass(frozen=True)
class Order:
    """One file to build: what the table says, the marker, and the two places."""

    key: str
    mutation: Mapping[str, Any]
    value: str
    green: Path
    red: Path
    run: Runner


ZIP: Final = "zip_member_replace"
ODF: Final = "odf_member_replace"
STRUCTURE: Final = "pdf_structure_insert"
STREAM: Final = "pdf_stream_insert"
IMAGE: Final = "image_layer_insert"
REVISION: Final = "pdf_revision_append"


def member_replace(order: Order) -> None:
    """The two ZIP kinds: take the package apart, change the part of the class, write it back."""
    package = Package(order.green)
    BUILT[order.key].write(package, str(order.mutation["members"][0]), order.value)
    package.write(order.red)


def qpdf_update(key: str, document_json: str, table: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    """The change of one PDF class as the text --update-from-json takes, out of the JSON of its file."""
    slot = str(mutation_of(key, table)["slots"][0])
    try:
        return updated(key, document_json, marker_of(key, slot, table))
    except Refused as reason:
        raise Refused(f"{key}: {str(reason).removeprefix(f'{key}: ')}") from None


def updated(key: str, document_json: str, value: str) -> str:
    recipe = BUILT.get(key)
    if recipe is None or recipe.kind not in (STRUCTURE, STREAM):
        raise Refused("this class is no order to qpdf")
    document = Document(document_json)
    recipe.write(document, value)
    return document.update()


def pdf_insert(order: Order) -> None:
    """The two qpdf kinds: read the counterpart as JSON, write the change, let qpdf put it in."""
    with tempfile.TemporaryDirectory(prefix=".mutate-", dir=order.red.parent) as folder:
        text = Path(folder) / "document.json"
        change = Path(folder) / "update.json"
        run_qpdf([str(order.green), *QPDF_READ, str(text)], order.run)
        update = updated(order.key, text.read_text(encoding="utf-8"), order.value)
        change.write_text(update, encoding="utf-8", newline="\n")
        switches = VARIANTS.get(order.key, ())
        run_qpdf([str(order.green), f"--update-from-json={change}", *switches, str(order.red)], order.run)


MRC_BUILDER: Final = HERE / "build_mrc.py"
# Six conversions of LibreOffice and a reading per picture, each with a limit of its own.
MRC_TIMEOUT_S: Final = 3600.0
DISCARD_TRIES: Final = 20
DISCARD_WAIT_S: Final = 0.5


def image_layer(order: Order) -> None:
    """Z09: the builder of the class writes the file; a counterpart cannot be given a scan by qpdf.

    The file carries the other two canaries of the class as well, because that builder proves
    them against each other. The slot of the mutation is the one the table names.
    """
    work = Path(tempfile.mkdtemp(prefix=".mrc-", dir=order.red.parent))
    try:
        said = order.run([sys.executable, "-I", str(MRC_BUILDER), str(work)], MRC_TIMEOUT_S)
        made = work / "files" / f"{order.key}.pdf"
        if said != "ok" or not made.is_file():
            raise Refused(f"{MRC_BUILDER.name} ended with {said} and gave no file for this class")
        made.replace(order.red)
    finally:
        discard(work)


def discard(folder: Path) -> None:
    """Remove a work folder; on Windows LibreOffice holds its profile for a moment after it ended."""
    for _ in range(DISCARD_TRIES):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(DISCARD_WAIT_S)
    raise Refused("the work folder of this class cannot be removed")


KINDS: Final[dict[str, Callable[[Order], None]]] = {
    ZIP: member_replace,
    ODF: member_replace,
    STRUCTURE: pdf_insert,
    STREAM: pdf_insert,
    IMAGE: image_layer,
}

# Every class with a builder. Which part and which slot it changes stands in the class table.
BUILT: Final[dict[str, Recipe]] = {
    "docx_cropped_image": Recipe(ZIP, cropped_image),
    "docx_textbox_fallback": Recipe(ZIP, textbox_fallback),
    "docx_smartart": Recipe(ZIP, smartart),
    "docx_chart_cache": Recipe(ZIP, chart_cache),
    "docx_data_binding": Recipe(ZIP, data_binding),
    "docx_glossary": Recipe(ZIP, glossary),
    "docx_header_variants": Recipe(ZIP, header_variant),
    "docx_properties": Recipe(ZIP, creator_of(b"</cp:coreProperties>")),
    "odt_conditional_text": Recipe(ODF, conditional_text),
    "odt_meta_thumbnail": Recipe(ODF, creator_of(b"</office:meta>")),
    "pdf_structtree": Recipe(STRUCTURE, alternative_text, "struct_alt"),
    "pdf_page_labels": Recipe(STRUCTURE, page_labels, "page_labels"),
    "pdf_named_dests": Recipe(STRUCTURE, name_tree, "names_dests"),
    "pdf_catalog_dests": Recipe(STRUCTURE, catalog_dests, "names_dests"),
    "pdf_actualtext": Recipe(STREAM, actual_text),
    "pdf_shared_header_xobject": Recipe(STREAM, shared_header),
    "pdf_rare_glyphs": Recipe(STREAM, rare_glyphs),
    **{key: Recipe(STREAM, structure_text) for key in VARIANTS},
    "pdf_overlay": Recipe(STREAM, overlay),
    "pdf_acrobat_sanitize": Recipe(STREAM, redact_mark),
    "pdf_mrc_substitute": Recipe(IMAGE, image_layer),
}
# The classes made of an Acrobat revision: the frozen file stands for them (D-05-09).
FROZEN: Final = ("pdf_signature", "pdf_incremental", "pdf_acrobat_incremental")


def uncovered(table: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Why table and builders do not cover each other, key by key; empty is clean (T-05-69)."""
    problems: list[str] = []
    wanted = {key: asked_by(entry["mutation"]) for key, entry in table.items() if entry.get("mutation")}
    offered = {key: recipe.asked for key, recipe in BUILT.items()} | dict.fromkeys(FROZEN, REVISION)
    for key in sorted(wanted.keys() | offered.keys()):
        if key not in offered:
            problems.append(f"{key}: the table asks for a mutation and no builder writes it")
        elif key not in wanted:
            problems.append(f"{key}: a builder stands here and the table asks for no mutation")
        elif wanted[key] != offered[key]:
            problems.append(f"{key}: the builder writes {offered[key]} and the table asks for {wanted[key]}")
    return problems


# -- one mutation -----------------------------------------------------------------------------


def mutate(
    key: str,
    counterpart: Path,
    outdir: Path,
    table: Mapping[str, Mapping[str, Any]] | None = None,
    run: Runner = run_group,
) -> tuple[Mutation, ...] | Frozen:
    """One file per slot of the mutation of a key; the counterpart is read and never written."""
    mutation = mutation_of(key, table)
    if key in FROZEN:
        file = FROZEN_FILES / f"{key}.pdf"
        if not file.is_file():
            raise Refused(f"{key}: the frozen file is not there")
        return Frozen(key, tuple(mutation["slots"]), file)
    recipe = BUILT.get(key)
    if recipe is None or recipe.asked != asked_by(mutation):
        raise Refused(f"{key}: no builder for {asked_by(mutation)}")
    suffix = f".{entry_of(key, table)['format']}"
    if counterpart.suffix != suffix:
        raise Refused(f"{key}: the counterpart is no {suffix} file")
    outdir.mkdir(parents=True, exist_ok=True)
    built: list[Mutation] = []
    for slot in mutation["slots"]:
        value = marker_of(key, slot, table)
        red = outdir / f"{key}.{slot}{suffix}"
        if red.resolve() == counterpart.resolve():
            raise Refused(f"{key}: the target is its own counterpart, and that one is never written")
        half = red.with_name(f"{red.name}.half")
        try:
            KINDS[recipe.kind](Order(key, mutation, value, counterpart, half, run))
            half.replace(red)
        except (Refused, OSError, KeyError, zipfile.BadZipFile) as reason:
            half.unlink(missing_ok=True)
            # An operating system error names its cause and never the path, which names the class file.
            said = str(reason) if isinstance(reason, Refused) else getattr(reason, "strerror", None)
            said = said or type(reason).__name__
            raise Refused(f"{key}: {said}") from None
        built.append(Mutation(key, slot, red, counterpart, fingerprint(value)))
    return tuple(built)


# -- the command line -------------------------------------------------------------------------

INDEX: Final = "mutations.json"


def counterparts(zoo: Path) -> dict[str, Path]:
    """The clean file of every format, all of them there before the first mutation is built."""
    files = {
        "pdf": zoo / "files" / "neutral_pdf.pdf",
        "odt": zoo / "files" / "neutral_odt.odt",
        "docx": FROZEN_FILES / "stage_b_neutral.docx",
    }
    lost = sorted(path.name for path in files.values() if not path.is_file())
    if lost:
        raise Refused(f"the counterparts {', '.join(lost)} are not there")
    return files


def build(zoo: Path, outdir: Path, run: Runner) -> tuple[list[Mutation], list[Frozen]]:
    """Every mutation of the table into outdir, and the index of them behind the last one."""
    index = outdir / INDEX
    # An index of an earlier run would speak for files this run did not finish.
    index.unlink(missing_ok=True)
    table = table_of()
    problems = uncovered(table)
    if problems:
        raise Refused("; ".join(problems))
    greens: dict[str, Path] = {}
    for kind, path in counterparts(zoo).items():
        greens[kind] = outdir / "green" / path.name
        greens[kind].parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, greens[kind])
    mutations: list[Mutation] = []
    frozen: list[Frozen] = []
    for key, entry in table.items():
        if not entry.get("mutation"):
            continue
        said = mutate(key, greens[str(entry["format"])], outdir / "red", table, run)
        if isinstance(said, Frozen):
            frozen.append(said)
        else:
            mutations.extend(said)
    text = json.dumps(
        {
            "mutations": [
                {
                    "key": one.key,
                    "slot": one.slot,
                    "red": one.red.relative_to(outdir).as_posix(),
                    "green": one.green.relative_to(outdir).as_posix(),
                    "fingerprint": one.fingerprint,
                }
                for one in mutations
            ],
            "frozen": [
                {
                    "key": one.key,
                    "slots": {slot: fingerprint(marker_of(one.key, slot, table)) for slot in one.slots},
                    "file": f"ci/zoo/files/{one.file.name}",
                }
                for one in frozen
            ],
        },
        indent=1,
    )
    half = outdir / f"{INDEX}.tmp"
    half.write_text(f"{text}\n", encoding="utf-8", newline="\n")
    half.replace(index)
    return mutations, frozen


def main(argv: list[str], run: Runner = run_group) -> int:
    if len(argv) != 2 or any(one.startswith("-") for one in argv):
        sys.stderr.write("usage: python -I mutate.py <zoo> <outdir>\n")
        return 2
    try:
        mutations, frozen = build(Path(argv[0]), Path(argv[1]), run)
    except Refused as refusal:
        sys.stderr.write(f"{refusal}\n")
        return 2
    for one in mutations:
        size = one.red.stat().st_size
        print(f"ZOO-MUTATE key={one.key} slot={one.slot} bytes={size} fingerprint={one.fingerprint}", flush=True)
    for one in frozen:
        print(f"ZOO-MUTATE key={one.key} frozen=ci/zoo/files/{one.file.name}", flush=True)
    print(f"ZOO-MUTATE-TOTAL mutations={len(mutations)} frozen={len(frozen)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
