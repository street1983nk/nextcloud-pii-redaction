"""The mutation builder of the leak zoo: the marker of a class, put into a clean counterpart (plan 05-19).

Success criterion 3 of phase 5 asks that every leak class built in on purpose is found. The
zoo file of a class answers half of that; the other half is this module: it takes a file that
carries no class at all and puts exactly one leak into it. Red is the mutated file and green is
the unchanged counterpart, and every call names both, so no test can forget the green side.

The rule of ci/zoo/classes.json holds here word for word: a marker comes back in with a foreign
tool and never with the redaction code. ZIP packages are taken apart with zipfile and changed as
bytes, without an XML tree. Neither the product nor any library that redacts or checks stands
behind this module; it imports the standard library and nothing else, and
tests/test_zoo_mutate.py holds that as a gate.

    mutation_of(key)                  the mutation entry of a key, out of the class table
    mutate(key, counterpart, outdir)  one Mutation per slot of that entry

Kind, part and slot of a mutation come out of the table; this module knows only HOW a part of a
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
"""

import hashlib
import json
import re
import zipfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

__all__ = ["Mutation", "Refused", "fingerprint", "mutate", "mutation_of"]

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


# How the part of a class is written. Which part, which slot and which kind stands in the table.
ZIP_RECIPES: Final[dict[str, Callable[[Package, str, str], None]]] = {
    "docx_cropped_image": cropped_image,
    "docx_textbox_fallback": textbox_fallback,
    "docx_smartart": smartart,
    "docx_chart_cache": chart_cache,
    "docx_data_binding": data_binding,
    "docx_glossary": glossary,
    "docx_header_variants": header_variant,
    "docx_properties": creator_of(b"</cp:coreProperties>"),
    "odt_conditional_text": conditional_text,
    "odt_meta_thumbnail": creator_of(b"</office:meta>"),
}


def member_replace(key: str, mutation: Mapping[str, Any], value: str, green: Path, red: Path) -> None:
    """The two ZIP kinds: take the package apart, change the part of the class, write it back."""
    recipe = ZIP_RECIPES.get(key)
    if recipe is None:
        raise Refused("no recipe writes this class")
    package = Package(green)
    recipe(package, str(mutation["members"][0]), value)
    package.write(red)


# -- one mutation -----------------------------------------------------------------------------

KINDS: Final[dict[str, Callable[[str, Mapping[str, Any], str, Path, Path], None]]] = {
    "zip_member_replace": member_replace,
    "odf_member_replace": member_replace,
}


def mutate(
    key: str, counterpart: Path, outdir: Path, table: Mapping[str, Mapping[str, Any]] | None = None
) -> tuple[Mutation, ...]:
    """One file per slot of the mutation of a key; the counterpart is read and never written."""
    mutation = mutation_of(key, table)
    suffix = f".{entry_of(key, table)['format']}"
    build = KINDS.get(str(mutation["kind"]))
    if build is None:
        raise Refused(f"{key}: no builder for the kind {mutation['kind']}")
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
            build(key, mutation, value, counterpart, half)
            half.replace(red)
        except (Refused, OSError, KeyError, zipfile.BadZipFile) as reason:
            half.unlink(missing_ok=True)
            said = str(reason) if isinstance(reason, Refused) else type(reason).__name__
            raise Refused(f"{key}: {said}") from None
        built.append(Mutation(key, slot, red, counterpart, fingerprint(value)))
    return tuple(built)
