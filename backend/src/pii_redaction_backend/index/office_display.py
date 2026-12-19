"""Display rules of DOCX/ODT: which characters the document does not show (plan 03-07, DOC-03).

Pure logic: no process start, no network. Only jailed children call this.

resolve_visibility reads only the parsed roots of OfficeResult.trees (plan
03-06) and the element position of every character; it parses nothing again.
It gives one Visibility bit word per character (array 'H', the vis column of
the store) and the hints hidden_text, unused_header_footer, white_text and
tiny_text, each with the number of places and without page, rect or text.

DOCX: the run properties come from the style chain, highest first: the run's
own w:rPr, its character style (w:rStyle), the paragraph style (w:pStyle, or
the default paragraph style), the table style of the enclosing table, and
w:docDefaults. Every style follows w:basedOn; the resolved properties are kept
per style id, so a chain is walked once, and a set of visited ids stops a
cycle (T-03-15). A cycle hides nothing by itself; the properties of its
members still count, and the number of cycles is DisplayResult.style_cycles.
The toggle properties w:vanish, w:specVanish and w:webHidden hide; the highest
explicit value wins (Word combines toggles in styles by XOR; reading them as
override can only report more, never less). Headers and footers: per w:sectPr
the references are inherited from the previous section, a first page header
counts only with w:titlePg of its section, an even page header only with
w:evenAndOddHeaders in settings.xml, and a header or footer part without any
reference is never shown.

ODT: automatic styles of the part itself and named styles of styles.xml,
style:parent-style-name with the same memo and cycle guard, paragraph style
then the enclosing spans. text:display none (and condition, which is shown only
under a condition) hides; so do text:hidden-text, a paragraph holding
text:hidden-paragraph and a section with text:display none or a condition,
unless text:is-hidden is false. text:conditional-text: only the attribute of
the branch not chosen by text:current-value is hidden. A header or footer with
style:display false, or one on a master page no style uses, is not displayed.

White: a text colour whose three channels are at least LIGHT_MIN on a
background that is light too (run shading, highlight, paragraph shading, cell
shading, page colour; ODT text and paragraph background). Tiny: a font size of
at most TINY_PT (owner decision O-03-02 of 2026-12-18: 1 pt itself counts, it
is the smallest size Word offers; before that the rule was strict, F1 in
03-TEXTS.md).

Assumptions A2 (display rules of headers and footers) and A3 (inheritance of
vanish and colour through styles) of 03-RESEARCH.md stay assumptions here: the
fixtures of 03-01 are raw XML, written by us; the leak zoo of phase 4 with
files saved by Word and LibreOffice is the later proof.
"""

from array import array
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Final

from pii_redaction_backend.index.model import MAX_HINT_COUNT, TINY_PT, Hint, HintType, Visibility
from pii_redaction_backend.index.office import (
    HEADER_FOOTER_PART,
    ODT_MAIN,
    OfficeResult,
    XmlUnit,
    _attribute,  # pyright: ignore[reportPrivateUsage] - same package, one reading of names
    _docx_plan,  # pyright: ignore[reportPrivateUsage] - same package, one way to find the main part
    _relations,  # pyright: ignore[reportPrivateUsage] - same package, one reading of relations
    _tag,  # pyright: ignore[reportPrivateUsage] - same package, one reading of names
    element_table,
    short_name,
)
from pii_redaction_backend.intake.zipcheck import normalized_name

# A colour channel at or above this value counts as light (white text, white background).
LIGHT_MIN: Final = 0xF0
HEX_DIGITS: Final = 6
# XSL-FO attributes of ODF styles; office.NAMESPACES has no short key for them, so they are read by Clark name.
FO: Final = "{urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0}"
# Font size of ODT text without any size; relative sizes resolve against it.
ODT_DEFAULT_PT: Final = 12.0
OFF_VALUES: Final = frozenset({"0", "false", "off"})
TOGGLES: Final = ("w:vanish", "w:specVanish", "w:webHidden")
STYLES_RELATION: Final = "/styles"
SETTINGS_RELATION: Final = "/settings"
HEADER_RELATIONS: Final = ("/header", "/footer")
# Word highlight names -> colour (ST_HighlightColor).
HIGHLIGHTS: Final[dict[str, str]] = {
    "black": "000000",
    "blue": "0000FF",
    "cyan": "00FFFF",
    "green": "00FF00",
    "magenta": "FF00FF",
    "red": "FF0000",
    "yellow": "FFFF00",
    "white": "FFFFFF",
    "darkBlue": "000080",
    "darkCyan": "008080",
    "darkGreen": "008000",
    "darkMagenta": "800080",
    "darkRed": "800000",
    "darkYellow": "808000",
    "darkGray": "808080",
    "lightGray": "C0C0C0",
}
ODT_PARAGRAPHS: Final = frozenset({"text:p", "text:h"})
ODT_SPANS: Final = frozenset({"text:span", "text:a"})
ODT_HEADERS: Final = frozenset(
    {
        "style:header",
        "style:header-left",
        "style:header-first",
        "style:footer",
        "style:footer-left",
        "style:footer-first",
    }
)
ODT_CARRIERS: Final = ODT_PARAGRAPHS | ODT_SPANS | frozenset({"text:hidden-text", "text:conditional-text"})
ODT_STYLES: Final = "styles.xml"
CONDITION_TRUE: Final = frozenset({"true", "1"})
UNITS_PT: Final[dict[str, float]] = {
    "pt": 1.0,
    "pc": 12.0,
    "in": 72.0,
    "cm": 72.0 / 2.54,
    "mm": 72.0 / 25.4,
    "px": 0.75,
}
HINT_ORDER: Final = (
    (HintType.HIDDEN_TEXT, Visibility.HIDDEN_STYLE),
    (HintType.UNUSED_HEADER_FOOTER, Visibility.NOT_DISPLAYED_PART),
    (HintType.WHITE_TEXT, Visibility.WHITE),
    (HintType.TINY_TEXT, Visibility.TINY),
)

type Props = dict[str, Any]


@dataclass(frozen=True, slots=True)
class DisplayResult:
    """Visibility bits per character, the display hints, the style cycles and the element counts."""

    bits: list[array]
    hints: list[Hint]
    style_cycles: int = 0
    # The size of the element table per part, from the tables this pass builds anyway: the writer
    # needs it for the upper bound of every anchor number and no part is walked a third time.
    elements: dict[str, int] = field(default_factory=dict)


def _on(element: Any, name: str = "w:val") -> bool:
    """A toggle: on unless its value is one of the off words."""
    value = _attribute(element, name)
    return value is None or value.strip().lower() not in OFF_VALUES


def _child(element: Any, name: str) -> Any:
    if element is None:
        return None
    return next((child for child in element if _tag(child) == name), None)


def _light(colour: str | None) -> bool:
    if colour is None:
        return False
    value = colour.strip().lstrip("#")
    if len(value) != HEX_DIGITS:
        return False
    try:
        channels = [int(value[i : i + 2], 16) for i in range(0, HEX_DIGITS, 2)]
    except ValueError:
        return False
    return all(channel >= LIGHT_MIN for channel in channels)


def _ancestors(element: Any) -> list[Any]:
    """The element and every ancestor, nearest first."""
    found = []
    while element is not None:
        found.append(element)
        element = element.getparent()
    return found


def _nearest(chain: list[Any], names: frozenset[str] | str) -> Any:
    wanted = frozenset({names}) if isinstance(names, str) else names
    return next((element for element in chain if _tag(element) in wanted), None)


class _Chain:
    """Resolved properties per style key with a memo and a visited set (T-03-15)."""

    def __init__(
        self, own: Callable[[Any], Props], parent: Callable[[Any], Any], merge: Callable[[Props, Props], Props]
    ):
        self._own = own
        self._parent = parent
        self._merge = merge
        self._memo: dict[Any, Props] = {}
        self.cycles: set[frozenset[Any]] = set()

    def props(self, key: Any, lookup: Callable[[Any], Any]) -> Props:
        path: list[tuple[Any, Any]] = []
        seen: dict[Any, int] = {}
        base: Props = {}
        current = key
        while current is not None:
            if current in self._memo:
                base = self._memo[current]
                break
            if current in seen:
                self.cycles.add(frozenset(item for item, _ in path[seen[current] :]))
                break
            style = lookup(current)
            if style is None:
                break
            seen[current] = len(path)
            path.append((current, style))
            current = self._parent(style)
        for item, style in reversed(path):
            base = self._merge(base, self._own(style))
            self._memo[item] = base
        return self._memo.get(key, base if not path else {})


def _update(base: Props, own: Props) -> Props:
    return {**base, **own}


# -- DOCX ------------------------------------------------------------------------------------------


def _shd_colour(element: Any) -> str | None:
    """The colour a w:shd paints: w:color for the solid pattern, else w:fill; auto paints nothing."""
    pattern = _attribute(element, "w:val")
    colour = _attribute(element, "w:color") if pattern == "solid" else _attribute(element, "w:fill")
    if colour is None or colour.strip().lower() == "auto":
        return None
    return colour


def _rpr_props(rpr: Any) -> Props:
    props: Props = {}
    if rpr is None:
        return props
    for child in rpr:
        name = _tag(child)
        if name in TOGGLES:
            props[name] = _on(child)
        elif name == "w:color" and _attribute(child, "w:val") is not None:
            props["color"] = _attribute(child, "w:val")
        elif name == "w:sz" and _attribute(child, "w:val") is not None:
            props["sz"] = _attribute(child, "w:val")
        elif name == "w:shd":
            props["shd"] = _shd_colour(child)
        elif name == "w:highlight":
            props["highlight"] = _attribute(child, "w:val")
    return props


def _ppr_props(ppr: Any) -> Props:
    shd = _child(ppr, "w:shd")
    return {} if shd is None else {"pshd": _shd_colour(shd)}


def _style_own(style: Any) -> Props:
    return {**_rpr_props(_child(style, "w:rPr")), **_ppr_props(_child(style, "w:pPr"))}


def _style_parent(style: Any) -> str | None:
    based = _child(style, "w:basedOn")
    return None if based is None else _attribute(based, "w:val")


class _DocxStyles:
    def __init__(self, root: Any) -> None:
        self.styles: dict[str, Any] = {}
        self.default_paragraph: str | None = None
        self.default_table: str | None = None
        self.defaults: Props = {}
        self.chain = _Chain(_style_own, _style_parent, _update)
        if root is None:
            return
        for element in root:
            name = _tag(element)
            if name == "w:style":
                style_id = _attribute(element, "w:styleId")
                if style_id and style_id not in self.styles:
                    self.styles[style_id] = element
                    default = _attribute(element, "w:default") is not None and _on(element, "w:default")
                    kind = _attribute(element, "w:type")
                    if default and kind == "paragraph" and self.default_paragraph is None:
                        self.default_paragraph = style_id
                    if default and kind == "table" and self.default_table is None:
                        self.default_table = style_id
            elif name == "w:docDefaults":
                rpr = _child(_child(element, "w:rPrDefault"), "w:rPr")
                ppr = _child(_child(element, "w:pPrDefault"), "w:pPr")
                self.defaults = {**_rpr_props(rpr), **_ppr_props(ppr)}
        for style_id in self.styles:  # every cycle of the part is counted, used or not
            self.props(style_id)

    def props(self, style_id: str | None) -> Props:
        if not style_id:
            return {}
        return self.chain.props(style_id, self.styles.get)


def _docx_settings_even(trees: dict[str, Any], main: str) -> bool:
    for _, kind, target in _relations(trees, main):
        root = _tree(trees, target) if kind.endswith(SETTINGS_RELATION) else None
        if root is not None:
            even = _child(root, "w:evenAndOddHeaders")
            return even is not None and _on(even)
    return False


def _tree(trees: dict[str, Any], name: str) -> Any:
    key = normalized_name(name)
    return next((root for part, root in trees.items() if normalized_name(part) == key), None)


def _docx_not_displayed(trees: dict[str, Any], main: str) -> set[str]:
    """Normalised names of header and footer parts no section shows (assumption A2)."""
    relations = _relations(trees, main)
    by_id = {rid: normalized_name(target) for rid, _, target in relations}
    parts = {normalized_name(target) for _, kind, target in relations if kind.endswith(HEADER_RELATIONS)}
    parts |= {normalized_name(part) for part in trees if HEADER_FOOTER_PART.fullmatch(normalized_name(part))}
    parts.discard(normalized_name(main))
    even = _docx_settings_even(trees, main)
    shown: set[str] = set()
    current: dict[tuple[str, str], str] = {}
    for section in trees[main].iter():
        if _tag(section) != "w:sectPr" or _tag(section.getparent()) == "w:sectPrChange":
            continue
        for reference in section:
            kind = {"w:headerReference": "header", "w:footerReference": "footer"}.get(_tag(reference))
            target = by_id.get(_attribute(reference, "r:id") or "")
            if kind is not None and target is not None:
                current[kind, _attribute(reference, "w:type") or "default"] = target
        title = _child(section, "w:titlePg")
        kinds = ["default"]
        if title is not None and _on(title):
            kinds.append("first")
        if even:
            kinds.append("even")
        shown.update(current[side, kind] for side in ("header", "footer") for kind in kinds if (side, kind) in current)
    return parts - shown


@dataclass(slots=True)
class _DocxPart:
    styles: _DocxStyles
    page: str | None
    memo: dict[int, tuple[int, Any]] = field(default_factory=dict)

    def element_bits(self, element: Any, position: int) -> tuple[int, Any]:
        """(bits, carrier) of an element; the carrier is its run, or its paragraph without a run."""
        if position in self.memo:
            return self.memo[position]
        chain = _ancestors(element)
        paragraph = _nearest(chain, "w:p")
        if paragraph is None:
            self.memo[position] = (0, None)
            return self.memo[position]
        run = next((item for item in chain[: chain.index(paragraph)] if _tag(item) == "w:r"), None)
        props = self._run_props(run, paragraph, _ancestors(paragraph))
        bits = 0
        if any(props.get(toggle) for toggle in TOGGLES):
            bits |= Visibility.HIDDEN_STYLE
        if _light(props.get("color")) and self._light_background(props):
            bits |= Visibility.WHITE
        if _tiny_half_points(props.get("sz")):
            bits |= Visibility.TINY
        self.memo[position] = (bits, run if run is not None else paragraph)
        return self.memo[position]

    def _run_props(self, run: Any, paragraph: Any, above: list[Any]) -> Props:
        styles = self.styles
        merged = dict(styles.defaults)
        table = _nearest(above, "w:tbl")
        if table is not None:
            # Without w:tblStyle (or without w:tblPr) Word takes the default table style (17.7.4.17).
            tstyle = _child(_child(table, "w:tblPr"), "w:tblStyle")
            merged.update(styles.props(_attribute(tstyle, "w:val") if tstyle is not None else styles.default_table))
        ppr = _child(paragraph, "w:pPr")
        pstyle = _child(ppr, "w:pStyle")
        merged.update(styles.props(_attribute(pstyle, "w:val") if pstyle is not None else styles.default_paragraph))
        merged.update(_ppr_props(ppr))
        if run is not None:
            rpr = _child(run, "w:rPr")
            rstyle = _child(rpr, "w:rStyle")
            if rstyle is not None:
                merged.update(styles.props(_attribute(rstyle, "w:val")))
            merged.update(_rpr_props(rpr))
        cell = _child(_child(_nearest(above, "w:tc"), "w:tcPr"), "w:shd")
        merged["cell"] = None if cell is None else _shd_colour(cell)
        return merged

    def _light_background(self, props: Props) -> bool:
        highlight = props.get("highlight")
        for colour in (
            props.get("shd"),
            HIGHLIGHTS.get(highlight) if highlight and highlight != "none" else None,
            props.get("pshd"),
            props.get("cell"),
            self.page,
        ):
            if colour is not None:
                return _light(colour)
        return True  # nothing painted: the white page


def _tiny_half_points(value: Any) -> bool:
    try:
        return value is not None and int(value) / 2 <= TINY_PT
    except (TypeError, ValueError):
        return False


def _docx_page_colour(main_root: Any) -> str | None:
    background = _child(main_root, "w:background")
    colour = None if background is None else _attribute(background, "w:color")
    return None if colour is None or colour.strip().lower() == "auto" else colour


# -- ODT -------------------------------------------------------------------------------------------


def _size(value: str | None) -> tuple[str, float] | None:
    if not value:
        return None
    text = value.strip()
    try:
        if text.endswith("%"):
            return ("pct", float(text[:-1]) / 100)
        for unit, factor in UNITS_PT.items():
            if text.endswith(unit):
                return ("pt", float(text[: -len(unit)]) * factor)
    except ValueError:
        return None
    return None


def _odt_own(style: Any) -> Props:
    props: Props = {}
    text = _child(style, "style:text-properties")
    if text is not None:
        display = _attribute(text, "text:display")
        if display is not None:
            props["display"] = display
        for key, name in (("color", "color"), ("bg", "background-color")):
            value = text.get(FO + name)
            if value is not None:
                props[key] = value
        size = _size(text.get(FO + "font-size"))
        if size is not None:
            props["size"] = size
    paragraph = _child(style, "style:paragraph-properties")
    if paragraph is not None:
        background = paragraph.get(FO + "background-color")
        if background is not None:
            props["pbg"] = background
    return props


def _odt_merge(base: Props, own: Props) -> Props:
    merged = {**base, **own}
    size, before = own.get("size"), base.get("size")
    if size is not None and size[0] == "pct" and before is not None:
        merged["size"] = (before[0], before[1] * size[1])
    return merged


class _OdtStyles:
    def __init__(self, trees: dict[str, Any]) -> None:
        self.named: dict[tuple[str, str], Any] = {}
        self.defaults: dict[str, Any] = {}
        self.automatic: dict[str, dict[tuple[str, str], Any]] = {}
        self.chain = _Chain(_odt_own, self._parent_key, _odt_merge)
        for part, root in trees.items():
            automatic: dict[tuple[str, str], Any] = {}
            for container in root:
                name = _tag(container)
                if name == "office:automatic-styles":
                    automatic.update(_styles_of(container))
                elif name == "office:styles":
                    self.named.update(_styles_of(container))
                    for style in container:
                        family = _attribute(style, "style:family")
                        if _tag(style) == "style:default-style" and family:
                            self.defaults.setdefault(family, style)
            self.automatic[part] = automatic
        for key in list(self.named):
            self.chain.props(("named", *key), self._lookup)

    @staticmethod
    def _parent_key(style: Any) -> Any:
        parent = _attribute(style, "style:parent-style-name")
        return None if not parent else ("named", _attribute(style, "style:family") or "", parent)

    def _lookup(self, key: Any) -> Any:
        scope, family, name = key
        if scope == "named":
            return self.named.get((family, name))
        return self.automatic.get(scope, {}).get((family, name))

    def props(self, part: str, family: str, name: str | None) -> Props:
        if not name:
            return {}
        if (family, name) in self.automatic.get(part, {}):
            return self.chain.props((part, family, name), self._lookup)
        return self.chain.props(("named", family, name), self._lookup)


def _styles_of(container: Any) -> dict[tuple[str, str], Any]:
    found: dict[tuple[str, str], Any] = {}
    for style in container:
        name, family = _attribute(style, "style:name"), _attribute(style, "style:family")
        if _tag(style) == "style:style" and name and family:
            found.setdefault((family, name), style)
    return found


def _is_hidden_flag(element: Any) -> bool:
    """text:is-hidden false means the condition shows it; anything else hides (fail towards a hint)."""
    value = _attribute(element, "text:is-hidden")
    return value is None or value.strip().lower() not in OFF_VALUES


def _used_master_pages(trees: dict[str, Any]) -> tuple[set[str], list[Any]]:
    masters: list[Any] = []
    named: set[str] = set()
    for root in trees.values():
        for element in root.iter():
            name = _tag(element)
            if name == "style:master-page":
                masters.append(element)
            for key, value in element.attrib.items():
                if short_name(key) == "style:master-page-name" and value:
                    named.add(value)
    used = {"Standard", *named}
    if masters:
        used.add(_attribute(masters[0], "style:name") or "")
    by_name = {_attribute(master, "style:name") or "": master for master in masters}
    todo = [name for name in used if name in by_name]
    while todo:
        follow = _attribute(by_name[todo.pop()], "style:next-style-name")
        if follow and follow not in used:
            used.add(follow)
            if follow in by_name:
                todo.append(follow)
    return used, masters


@dataclass(slots=True)
class _OdtPart:
    part: str
    styles: _OdtStyles
    unused_masters: set[str]
    memo: dict[int, tuple[int, Any]] = field(default_factory=dict)

    def element_bits(self, element: Any, position: int) -> tuple[int, Any]:
        if position in self.memo:
            return self.memo[position]
        chain = _ancestors(element)
        bits = 0
        header = _nearest(chain, ODT_HEADERS)
        if header is not None and self.header_hidden(header):
            bits |= Visibility.NOT_DISPLAYED_PART
        if any(self._hides(item) for item in chain):
            bits |= Visibility.HIDDEN_STYLE
        paragraph = _nearest(chain, ODT_PARAGRAPHS)
        if paragraph is not None:
            props = self._props(chain, paragraph)
            if props.get("display", "true") != "true":
                bits |= Visibility.HIDDEN_STYLE
            if _light(props.get("color")) and _light_or_none(props.get("bg"), props.get("pbg")):
                bits |= Visibility.WHITE
            size = props.get("size")
            points = size[1] if size is not None and size[0] == "pt" else None
            if size is not None and size[0] == "pct":
                points = ODT_DEFAULT_PT * size[1]
            if points is not None and points <= TINY_PT:
                bits |= Visibility.TINY
        self.memo[position] = (bits, _nearest(chain, ODT_CARRIERS))
        return self.memo[position]

    def header_hidden(self, header: Any) -> bool:
        display = _attribute(header, "style:display")
        if display is not None and display.strip().lower() in OFF_VALUES:
            return True
        master = header.getparent()
        return master is not None and (_attribute(master, "style:name") or "") in self.unused_masters

    @staticmethod
    def _hides(element: Any) -> bool:
        name = _tag(element)
        if name == "text:hidden-text":
            return _is_hidden_flag(element)
        if name in ODT_PARAGRAPHS:
            flag = _child(element, "text:hidden-paragraph")
            return flag is not None and _is_hidden_flag(flag)
        if name == "text:section":
            display = _attribute(element, "text:display")
            if display is not None:
                return display != "true"
            return _attribute(element, "text:condition") is not None
        return False

    def _props(self, chain: list[Any], paragraph: Any) -> Props:
        styles = self.styles
        merged: Props = _odt_own(styles.defaults["paragraph"]) if "paragraph" in styles.defaults else {}
        merged = _odt_merge(merged, styles.props(self.part, "paragraph", _attribute(paragraph, "text:style-name")))
        for span in reversed(chain[: chain.index(paragraph)]):
            if _tag(span) in ODT_SPANS:
                merged = _odt_merge(merged, styles.props(self.part, "text", _attribute(span, "text:style-name")))
        return merged


def _light_or_none(*colours: str | None) -> bool:
    for colour in colours:
        if colour is not None and colour.strip().lower() != "transparent":
            return _light(colour)
    return True


def _conditional_hidden(element: Any, slot: str) -> bool:
    """Only the attribute of the branch text:current-value did not choose is hidden."""
    if not slot.startswith("@") or _tag(element) != "text:conditional-text":
        return False
    name = short_name(slot[1:])
    current = _attribute(element, "text:current-value")
    if current is None:
        return name in ("text:string-value-if-true", "text:string-value-if-false")
    chosen = current.strip().lower() in CONDITION_TRUE
    return name == ("text:string-value-if-false" if chosen else "text:string-value-if-true")


# -- assembly --------------------------------------------------------------------------------------


@dataclass(slots=True)
class _Tally:
    places: dict[Visibility, set[int]] = field(default_factory=dict)
    hidden_parts: set[str] = field(default_factory=set)

    def add(self, bits: int, carrier: Any, char: str) -> None:
        """Count the carrier (run, span, field) of a visible-text character once per flag; trees outlive the tally."""
        if char.isspace():
            return
        for flag in (Visibility.HIDDEN_STYLE, Visibility.WHITE, Visibility.TINY):
            if bits & flag:
                self.places.setdefault(flag, set()).add(id(carrier))

    def hints(self) -> list[Hint]:
        counts = {flag: len(found) for flag, found in self.places.items()}
        counts[Visibility.NOT_DISPLAYED_PART] = len(self.hidden_parts)
        return [
            Hint(word, None, None, min(counts[flag], MAX_HINT_COUNT))
            for word, flag in HINT_ORDER
            if counts.get(flag, 0) > 0
        ]


def _unit_bits(unit: XmlUnit, table: list[Any], resolver: Any, part_bits: int, tally: _Tally) -> array:
    bits = array("H")
    for char, position, anchor in zip(unit.chars, unit.elements, unit.anchors, strict=True):
        value = part_bits
        element = table[position]
        if resolver is not None:
            found, carrier = resolver.element_bits(element, position)
            value |= found
            if _conditional_hidden(element, anchor.slot):
                value |= Visibility.HIDDEN_STYLE
                carrier = element
            if carrier is not None:
                tally.add(value, carrier, char)
        bits.append(value)
    return bits


def resolve_visibility(result: OfficeResult) -> DisplayResult:
    """Visibility bits per character of every unit and the display hints of DOCX/ODT."""
    trees = result.trees
    tables = {part: element_table(root) for part, root in trees.items()}
    tally = _Tally()
    resolvers: dict[str, Any] = {}
    not_displayed: set[str] = set()
    cycles = 0
    if result.fmt == "docx":
        main = _docx_plan(trees)[0]
        if main is not None:
            styles_target = next(
                (target for _, kind, target in _relations(trees, main) if kind.endswith(STYLES_RELATION)), None
            )
            styles = _DocxStyles(None if styles_target is None else _tree(trees, styles_target))
            page = _docx_page_colour(trees[main])
            resolvers = {part: _DocxPart(styles, page) for part in trees}
            not_displayed = _docx_not_displayed(trees, main)
            cycles = len(styles.chain.cycles)
            tally.hidden_parts = {part for part in trees if normalized_name(part) in not_displayed}
    else:
        styles = _OdtStyles({part: trees[part] for part in (ODT_MAIN, ODT_STYLES) if part in trees})
        used, masters = _used_master_pages(trees)
        unused = {_attribute(master, "style:name") or "" for master in masters} - used
        resolvers = {part: _OdtPart(part, styles, unused) for part in trees}
        for part, root in trees.items():
            for element in root.iter():
                if _tag(element) in ODT_HEADERS and resolvers[part].header_hidden(element):
                    tally.hidden_parts.add(f"{part}#{len(tally.hidden_parts)}")
        cycles = len(styles.chain.cycles)
    bits: list[array] = []
    for unit in result.units:
        part_bits = Visibility.NOT_DISPLAYED_PART if normalized_name(unit.part) in not_displayed else 0
        bits.append(_unit_bits(unit, tables[unit.part], resolvers.get(unit.part), int(part_bits), tally))
    return DisplayResult(
        bits=bits,
        hints=tally.hints(),
        style_cycles=cycles,
        elements={part: len(table) for part, table in tables.items()},
    )
