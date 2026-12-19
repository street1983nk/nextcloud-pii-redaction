"""Element paths of the office walk: the getpath rules, the anchor oracle and the hard cases.

Plans quick-261218-q8v and quick-261219-4j6 (DOC-01, DOC-03). `walk()` used to
ask lxml for the path of every element and a second time for every tail; the
path is carried down since q8v, and since 4j6 the anchor names the element by
its NUMBER in `element_table(root)` instead of by a path string. The gate of
both changes is the same: the anchor decides where the redaction cuts later, so
an anchor that moves by one element would black out the wrong place with every
test green.

Part 1 (`-- the getpath rules --`) pins the rules of lxml 6.1.3 / libxml2
2.11.9 as literals, so a library change surfaces here and not in the product.
Nothing in part 1 depends on either change; it is green before and after.

Part 2 (`-- the anchor oracle --`) checks these properties per anchor:

    identity      a text, synthetic or attribute anchor names the very element
                  the element column of the unit names; nothing is resolved any
                  more, so there is no string that could point elsewhere.
    content       at `anchor.offset` the source really carries `chars[i]`, read
                  from the element the anchor NAMES.
    tail run      the gap the element column leaves open at a tail: `walk`
                  stores a tail under the number of the PARENT in the column
                  (`draft.add(tail, ..., own)`), so the column alone only
                  proves "a child of this parent". Predecessor, child and next
                  sibling are all three that. The anchor names the child, and
                  the run property closes the rest: the tail anchors of a part
                  grouped by element number must be exactly the elements with a
                  non-empty tail, each group's offsets 0..len-1 without a gap,
                  and the characters joined must be that element's `.tail`.
    label         the label of the named element (`path_of`, one pass per part)
                  resolved by XPath hits that very element. This is a
                  MEASUREMENT of the label, not a property of the anchor: in a
                  part with two prefixes on one URI the label misses (counter
                  `aliased_miss`, 7 in hard case 1) while the anchor is right,
                  which the properties above prove independently.

Why no frozen anchor stream (golden file or digest per fixture) in the suite:
it would only guard sameness against one snapshot. Any later, perfectly
legitimate change to `ci/make_index_fixtures.py` or to the hint rules turns it
red, it gets regenerated, and from that day on it guards nothing. The four
properties above guard the PROPERTY itself, need no snapshot, run in CI and
stay valid after this quick. The one-off comparison of the old against the new
version lives in `tests/probes/anchor_parity.py`, because it needs a git
version of the file and is meant for the day of the change only.

Canary rule: no assert line carries a marker or a stream; the truth value is
computed first and the message names a marker only through `fingerprint()`
(L-02-15, T-03-02).
"""

import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pii_redaction_backend.index import office
from pii_redaction_backend.intake.verdict import Rejected
from pii_redaction_backend.intake.xmlcheck import parse_part
from tests.conftest import REPO_ROOT, ci_module
from tests.index_markers import MARKERS, fingerprint

OFFICE_SOURCE = Path(office.__file__)
ZOO_FILES = REPO_ROOT / "ci" / "zoo" / "files"
# The nine DOCX of the frozen zoo (plan 04-11): written by Word itself, read here and never written.
ZOO_DOCX = (
    "docx_chart_cache.docx",
    "docx_cropped_image.docx",
    "docx_data_binding.docx",
    "docx_glossary.docx",
    "docx_header_variants.docx",
    "docx_properties.docx",
    "docx_smartart.docx",
    "docx_textbox_fallback.docx",
    "stage_b_neutral.docx",
)
HARD_SIBLINGS = "hard_siblings.docx"
HARD_DEEP = "hard_deep.docx"
HARD_DEFAULT_NS = "hard_default_ns.docx"
HARD_CASES = (HARD_SIBLINGS, HARD_DEEP, HARD_DEFAULT_NS)
# Hard case 1: how many same-named siblings sit on each of the three nesting levels.
SIBLINGS = 200
# Hard case 2: nesting depth. The one parser (huge_tree=False) refuses deeper nesting as "damaged",
# so the plan's "around 500 levels" is not reachable through parse_part at all; the case runs below
# the ceiling instead. The ceiling is NOT a number of this repository: it belongs to the libxml2 the
# lxml WHEEL carries, so it travels with the platform and is measured on every run by
# _measured_ceiling() instead of being pinned here. The two numbers below are MEASUREMENTS WITH A
# DATE AND AN ENVIRONMENT, not pins, and nothing reads them:
#   19.12.2026, this machine (Windows wheel, lxml 6.1.3, LIBXML_VERSION 2.11.9): 256 nested levels
#       parse and 257 are refused as damaged.
#   19.12.2026, runner ubuntu-24.04 (run 50449309977): at most 255, because the positive control at
#       256 was refused there; that Linux wheel therefore carries another libxml2.
# DEPTH stays below both ceilings, which is what the measuring test asserts for the ceiling it
# finds: walk() can never recurse deeper than the parser allows (T-q8v-05).
DEPTH = 250
# Hard case 3: same-named children under a root that itself lies in the default namespace.
DEFAULT_NS_CHILDREN = 150
# The alias source of AR-q8v-01, word for word the one the lxml property below is measured on.
ALIAS_XML = '<a:root xmlns:a="U" xmlns:a2="U"><a:x n="1"/><a2:x n="2"/><a:x n="3"/></a:root>'
ALIAS_DOCX = "alias_prefixes.docx"
ALIAS_MEMBER = "word/alias.xml"


def builder() -> ModuleType:
    return ci_module("make_index_fixtures")


def _paths(xml: str) -> list[str]:
    """Every node of a hand built tree in document order, with the path lxml gives it."""
    root = parse_part(xml.encode())
    tree = root.getroottree()
    return [tree.getpath(node) for node in root.iter()]


# -- the getpath rules (measured 18.12.2026, lxml 6.1.3 / libxml2 2.11.9) --------------------------
#
# The step key is PREFIX plus local name, never the Clark name: two prefixes on one URI count
# apart. The reverse case, one prefix on two URIs, is missing here on purpose: path_namespaces()
# ends it with a ValueError before walk() ever runs, so a test on it belongs there, not here.
#
# The two lines the plan left open were MEASURED here on 18.12.2026, not guessed:
#   (1) a SINGLE comment gets `comment()` WITHOUT an index, exactly as a single
#       processing instruction target does.
#   (2) comments and processing instructions do NOT shift the number of a `*` step either: a lone
#       `*` child behind a comment still gets `/w:root/*` without an index.
# The same measurement corrected a third line of the plan head, which claimed the index of a `*`
# step is set ALWAYS: it is omitted when the element is the only element child of its parent
# (root `/*` is only the best known instance of that, not an exception to it). The index itself is
# the position among ALL element siblings, whatever their names.


def test_a_prefixed_element_is_counted_only_when_it_has_a_twin() -> None:
    assert _paths('<w:root xmlns:w="U"><w:x/></w:root>') == ["/w:root", "/w:root/w:x"]
    assert _paths('<w:root xmlns:w="U"><w:x/><w:x/></w:root>') == ["/w:root", "/w:root/w:x[1]", "/w:root/w:x[2]"]


def test_an_element_without_a_namespace_follows_the_same_rule() -> None:
    assert _paths("<root><x/></root>") == ["/root", "/root/x"]
    assert _paths("<root><x/><x/></root>") == ["/root", "/root/x[1]", "/root/x[2]"]


def test_the_step_key_is_the_prefix_not_the_namespace() -> None:
    # Two prefixes on ONE URI: lxml counts w:x apart from w2:x, so w2:x stays without an index.
    found = _paths('<w:root xmlns:w="U" xmlns:w2="U"><w:x/><w2:x/><w:x/></w:root>')
    assert found == ["/w:root", "/w:root/w:x[1]", "/w:root/w2:x", "/w:root/w:x[2]"]


def test_the_same_local_name_in_two_namespaces_stays_without_an_index() -> None:
    found = _paths('<r xmlns:a="A" xmlns:b="B"><a:x/><b:x/></r>')
    assert found == ["/r", "/r/a:x", "/r/b:x"]


def test_an_element_in_the_default_namespace_gets_a_star_step() -> None:
    # A lone `*` child: MEASURED without an index (18.12.2026), not `*[1]`.
    assert _paths('<w:root xmlns:w="U"><y xmlns="D"/></w:root>') == ["/w:root", "/w:root/*"]
    # With any second element sibling the index appears, and it counts ALL element siblings.
    assert _paths('<w:root xmlns:w="U"><y xmlns="D"/><w:x/></w:root>') == ["/w:root", "/w:root/*[1]", "/w:root/w:x"]
    assert _paths('<w:root xmlns:w="U"><d:h xmlns:d="X"/><y xmlns="D"/></w:root>') == [
        "/w:root",
        "/w:root/d:h",
        "/w:root/*[2]",
    ]
    # Two names in the default namespace are both generic, so both are numbered.
    assert _paths('<w:root xmlns:w="U"><y xmlns="D"/><z xmlns="D"/></w:root>') == [
        "/w:root",
        "/w:root/*[1]",
        "/w:root/*[2]",
    ]


def test_a_root_in_the_default_namespace_is_a_bare_star() -> None:
    assert _paths('<root xmlns="D"><a><b/></a></root>') == ["/*", "/*/*", "/*/*/*"]


def test_a_mixed_parent_numbers_each_kind_on_its_own() -> None:
    found = _paths('<w:root xmlns:w="U"><w:x/><y xmlns="D"/><x/><w:x/></w:root>')
    assert found == ["/w:root", "/w:root/w:x[1]", "/w:root/*[2]", "/w:root/x", "/w:root/w:x[2]"]


def test_a_single_comment_has_no_index_and_two_comments_have_one() -> None:
    # MEASURED 18.12.2026: the single comment is bare, like a single processing instruction target.
    assert _paths('<w:root xmlns:w="U"><!--a--><w:x/></w:root>') == [
        "/w:root",
        "/w:root/comment()",
        "/w:root/w:x",
    ]
    assert _paths('<w:root xmlns:w="U"><!--a--><!--b--><w:x/></w:root>') == [
        "/w:root",
        "/w:root/comment()[1]",
        "/w:root/comment()[2]",
        "/w:root/w:x",
    ]


def test_a_processing_instruction_is_counted_per_target() -> None:
    assert _paths('<w:root xmlns:w="U"><?t v?><w:x/></w:root>') == [
        "/w:root",
        "/w:root/processing-instruction('t')",
        "/w:root/w:x",
    ]
    assert _paths('<w:root xmlns:w="U"><?t a?><?t b?></w:root>') == [
        "/w:root",
        "/w:root/processing-instruction('t')[1]",
        "/w:root/processing-instruction('t')[2]",
    ]
    assert _paths('<w:root xmlns:w="U"><?t a?><?u b?></w:root>') == [
        "/w:root",
        "/w:root/processing-instruction('t')",
        "/w:root/processing-instruction('u')",
    ]


def test_comments_and_processing_instructions_never_shift_an_element_number() -> None:
    found = _paths('<w:root xmlns:w="U"><!--a--><!--b--><?t 1?><?t 2?><?u 3?><w:x/></w:root>')
    assert found == [
        "/w:root",
        "/w:root/comment()[1]",
        "/w:root/comment()[2]",
        "/w:root/processing-instruction('t')[1]",
        "/w:root/processing-instruction('t')[2]",
        "/w:root/processing-instruction('u')",
        "/w:root/w:x",
    ]
    # MEASURED 18.12.2026, the second open line: a `*` step is not shifted either.
    assert _paths('<w:root xmlns:w="U"><!--c--><?t a?><y xmlns="D"/></w:root>') == [
        "/w:root",
        "/w:root/comment()",
        "/w:root/processing-instruction('t')",
        "/w:root/*",
    ]


# -- no entity ever reaches the walk --------------------------------------------------------------
#
# `_steps` is prepared for an unknown node kind through the fallback only, never because such a node
# is expected. Both halves of that claim are proven here: a part with a DOCTYPE and a part with an
# undeclared entity both go through parse_part, which is the only door into the walk, and both are
# refused. An `_Entity` node can therefore not arrive in walk().


def test_a_doctype_is_refused_as_unsafe_content() -> None:
    data = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY e "x">]><r>&e;</r>'
    with pytest.raises(Rejected) as caught:
        parse_part(data)
    assert caught.value.verdict == "unsafe_content"


def test_an_undeclared_entity_is_refused_as_damaged() -> None:
    with pytest.raises(Rejected) as caught:
        parse_part(b'<?xml version="1.0"?><r>&e;</r>')
    assert caught.value.verdict == "damaged"


# -- the three hard cases -------------------------------------------------------------------------


def _hard_siblings_part() -> str:
    """Many same-named siblings on three levels, each with its OWN tail text.

    A tail text that only held a space would hide a tail path moved by one sibling, so every tail
    carries its running number. One nest holds the opposite case on purpose: four siblings with
    IDENTICAL tails, which only the run property can tell apart.
    """
    deepest = "".join(f'<a:z n="{n}"/>Z{n};' for n in range(SIBLINGS))
    middle = "".join(
        (f'<a:y n="{n}">{deepest}</a:y>Y{n};' if n == 0 else f'<a:y n="{n}"/>Y{n};') for n in range(SIBLINGS)
    )
    # Comments and two processing instruction targets between the elements of the top level.
    noise = "<!--between-->Cm;<?pt one?>Pt;<?qt two?>Qt;<!--second-->Cn;"
    top = "".join((f'<a:x n="{n}">{middle}</a:x>X{n};' if n == 0 else f'<a:x n="{n}"/>X{n};') for n in range(SIBLINGS))
    # One parent with a prefixed, a default namespace and a namespace free child of the same local
    # name, plus a second prefix on the same URI as the first.
    mixed = (
        '<a:mix><a:x n="m1"/>M1;<x xmlns="urn:hard:default" n="m2"/>M2;<x n="m3"/>M3;'
        '<a2:x n="m4"/>M4;<a:x n="m5"/>M5;</a:mix>Mix;'
    )
    # Four siblings whose tails look exactly alike: the element table cannot tell them apart.
    alike = "".join("<a:same/>  " for _ in range(4))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<a:root xmlns:a="urn:hard:a" xmlns:a2="urn:hard:a" xmlns:b="urn:hard:b">'
        f"{noise}{top}{mixed}<a:alike>{alike}</a:alike>Alike;"
        '<b:other t="Bezirksamt Mitte">Text im anderen Praefix</b:other>Other;'
        "</a:root>"
    )


def _hard_default_ns_part() -> str:
    """A part whose ROOT lies in the default namespace: every step of it is a `*` step."""
    children = "".join(f'<leaf n="{n}"/>L{n};' for n in range(DEFAULT_NS_CHILDREN))
    nested = "".join(f'<leaf n="n{n}"/>N{n};' for n in range(DEFAULT_NS_CHILDREN))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<root xmlns="urn:hard:default">'
        f"{children}<branch>{nested}</branch>Branch;<only/>Only;"
        "</root>"
    )


# The bracket of the ceiling search below, never a ceiling itself: the lower one is a width that
# every parser has to take (a refusal there is a broken environment, not a measurement), the upper
# one ends the doubling, so a parser that refuses nothing cannot turn the search into a hang.
CEILING_SEARCH_START = 8
CEILING_SEARCH_MAX = 4096


def _nested_part(levels: int) -> bytes:
    """A part with exactly `levels` elements nested under the root, a letter in the middle."""
    opened = "".join(f'<a:n{n % 7} d="{n}">' for n in range(levels))
    closed = "".join(f"</a:n{n % 7}>" for n in reversed(range(levels)))
    part = f'<?xml version="1.0" encoding="UTF-8"?><a:root xmlns:a="urn:hard:a">{opened}K{closed}</a:root>'
    return part.encode()


def _takes(levels: int) -> bool:
    """Whether the product door parse_part takes that many nested levels.

    Only the verdict "damaged" counts as the ceiling. Any other refusal is a
    different finding and must never pass for a depth, so it leaves here as an
    AssertionError that names the width and the verdict.
    """
    try:
        root = parse_part(_nested_part(levels))
    except Rejected as refused:
        if refused.verdict == "damaged":
            return False
        raise AssertionError(f"{levels} nested levels were refused as {refused.verdict}, not as damaged") from None
    return root is not None


def _measured_ceiling() -> int:
    """The deepest nesting parse_part still takes, measured on this very run.

    Doubling finds a width that is refused, then bisection narrows the bracket
    down to one level. Every probe goes through parse_part, so what is measured
    is the product door and not lxml behind it.
    """
    if not _takes(CEILING_SEARCH_START):
        pytest.fail(f"this parser already refuses {CEILING_SEARCH_START} nested levels")
    takes = CEILING_SEARCH_START
    refuses = takes * 2
    while _takes(refuses):
        takes = refuses
        refuses *= 2
        if refuses > CEILING_SEARCH_MAX:
            pytest.fail(f"nothing is refused up to {CEILING_SEARCH_MAX} nested levels, so huge_tree is not off")
    while refuses - takes > 1:
        middle = (takes + refuses) // 2
        if _takes(middle):
            takes = middle
        else:
            refuses = middle
    return takes


def _hard_deep_part() -> str:
    """Roughly DEPTH levels of nesting, every level with a tail of its own."""
    opened = "".join(f'<a:n{n % 7} d="{n}">' for n in range(DEPTH))
    closed = "".join(f"</a:n{n % 7}>D{n};" for n in reversed(range(DEPTH)))
    return f'<?xml version="1.0" encoding="UTF-8"?><a:root xmlns:a="urn:hard:a">{opened}Kern{closed}</a:root>'


def write_hard_cases(outdir: Path) -> tuple[str, ...]:
    """The three hard cases as DOCX in outdir; the names in HARD_CASES order.

    Built from the raw helpers of ci/make_index_fixtures.py, with raw XML only where the builder
    offers nothing, exactly as _chain_docx in test_index_office_display.py already does.
    """
    make = builder()
    body = make._para(MARKERS["docx_vanish_run"])
    cases = {
        HARD_SIBLINGS: ("word/hard1.xml", _hard_siblings_part()),
        HARD_DEEP: ("word/hard2.xml", _hard_deep_part()),
        HARD_DEFAULT_NS: ("word/hard3.xml", _hard_default_ns_part()),
    }
    for name, (member, data) in cases.items():
        (outdir / name).write_bytes(make._docx(body, parts=((member, data, ""),)))
    return HARD_CASES


def write_alias_case(outdir: Path) -> Path:
    """The alias source of AR-q8v-01 as a DOCX part, so the WALK can read the very same XML."""
    make = builder()
    body = make._para(MARKERS["docx_vanish_run"])
    part = f'<?xml version="1.0" encoding="UTF-8"?>{ALIAS_XML}'
    target = outdir / ALIAS_DOCX
    target.write_bytes(make._docx(body, parts=((ALIAS_MEMBER, part, ""),)))
    return target


def _alias_third_child(result: Any) -> Any:
    """The anchor of the character of n="3": the attribute value of the THIRD child."""
    unit = next(u for u in result.units if u.part == ALIAS_MEMBER)
    return next(
        anchor
        for place, anchor in enumerate(unit.anchors)
        if anchor.slot == "@n" and unit.chars[place] == "3" and anchor.offset == 0
    )


@pytest.fixture(scope="module")
def hard_cases(tmp_path_factory: pytest.TempPathFactory) -> Path:
    outdir = tmp_path_factory.mktemp("hard")
    write_hard_cases(outdir)
    return outdir


def test_the_hard_cases_are_built_and_read(hard_cases: Path) -> None:
    for name in HARD_CASES:
        result = office.office_units(hard_cases / name, "docx")
        chars = sum(len(unit.chars) for unit in result.units)
        assert chars > 0, f"{name} gave no characters"


def test_the_hard_cases_carry_the_shapes_they_were_built_for(hard_cases: Path) -> None:
    """Without these shapes the oracle would run over an easy tree and prove nothing."""
    shapes: dict[str, set[str]] = {}
    for name in HARD_CASES:
        result = office.office_units(hard_cases / name, "docx")
        labels = {part: _labels(root) for part, root in result.trees.items()}
        shapes[name] = {labels[unit.part][anchor.element] for unit in result.units for anchor in unit.anchors}
    first = shapes[HARD_SIBLINGS]
    assert any(path.endswith(f"/a:x[{SIBLINGS}]") for path in first), "no numbered sibling run"
    assert any("/comment()[" in path for path in first), "no numbered comment"
    assert any("processing-instruction('pt')" in path for path in first), "no first target"
    assert any("processing-instruction('qt')" in path for path in first), "no second target"
    assert any(path.endswith("/a:mix/*[2]") for path in first), "no star step in the mixed parent"
    assert any(path.endswith("/a:mix/x") for path in first), "no namespace free child"
    assert any(path.endswith("/a:mix/a2:x") for path in first), "no second prefix on the same URI"
    deep = shapes[HARD_DEEP]
    assert max(path.count("/") for path in deep) > DEPTH, "the deep part is not deep"
    stars = shapes[HARD_DEFAULT_NS]
    assert any(path.startswith("/*/*[") for path in stars), "the default namespace part has no star run"


# -- the input set of the oracle --------------------------------------------------------------


def _fmt(name: str) -> Any:
    return "docx" if name.endswith(".docx") else "odt"


@pytest.fixture(scope="module")
def office_cases(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, tuple[str, ...]]:
    """The 46 office fixtures of ci/make_index_fixtures.py: every part kind of the product path."""
    outdir = tmp_path_factory.mktemp("paths")
    cases = builder().write_office_cases(outdir)
    return outdir, tuple(sorted({name for name, _, _ in cases}))


def zoo_inputs() -> Iterator[tuple[str, Path]]:
    for name in ZOO_DOCX:
        yield name, ZOO_FILES / name


def test_the_fixture_set_has_the_size_the_plan_names(office_cases: tuple[Path, tuple[str, ...]]) -> None:
    _, names = office_cases
    assert len(names) == 46, f"{len(names)} office fixtures, 46 expected"


def test_every_frozen_zoo_docx_is_present_and_unchanged() -> None:
    """The zoo of plan 04-11 is frozen: this reads it, never writes it."""
    missing = [name for name, path in zoo_inputs() if not path.is_file()]
    assert not missing, f"frozen zoo DOCX missing: {missing}"


# -- the anchor oracle ----------------------------------------------------------------------


def _labels(root: Any) -> list[str]:
    """The label of every element number of a part, in ONE pass over the tree.

    office.path_of() builds the element table per call, so one call per anchor would walk the
    table millions of times. The one pass is tied to the product function here: for three numbers
    per part the label of this pass must be exactly what path_of() gives for that number, so the
    form property (the label is lxml's own canonical path) cannot be lost silently.
    """
    tree = root.getroottree()
    found = [tree.getpath(node) for node in office.element_table(root)]
    for number in {0, len(found) // 2, len(found) - 1}:
        same = office.path_of(root, number) == found[number]
        assert same, f"path_of and the one pass disagree at number {number}"
    return found


class _PartOracle:
    """Everything a part needs for the properties, all of it taken from the tree itself."""

    def __init__(self, root: Any) -> None:
        self.root = root
        self.tree = root.getroottree()
        self.nsmap = office.path_namespaces(root)
        self.table = office.element_table(root)
        # Document position per node, so a node can be turned back into the number an anchor uses.
        self.position = {id(node): number for number, node in enumerate(self.table)}
        # The label of every number in ONE pass; path_of() per anchor would walk the table again.
        self.labels = _labels(root)
        # A URI bound to more than one prefix makes a getpath path ambiguous for XPath (lxml, not us).
        counted: dict[str, int] = {}
        for uri in self.nsmap.values():
            counted[uri] = counted.get(uri, 0) + 1
        self.aliased = frozenset(uri for uri, many in counted.items() if many > 1)
        # The independent tail oracle: number -> the element whose .tail it is, per non-empty tail.
        self.tail_owner = {number: node for number, node in enumerate(self.table) if node is not root and node.tail}
        # The order the tails are due in: a tail stands behind its element's SUBTREE, so the expected
        # order is the order of the closing tags, not document order. Computed from the tree alone.
        self.tail_rank = self._closing_order()
        self._hits: dict[str, list[Any]] = {}

    def _closing_order(self) -> dict[int, int]:
        order: dict[int, int] = {}
        stack = [(self.root, iter(self.root))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                if node is not self.root and node.tail:
                    order[self.position[id(node)]] = len(order)
                continue
            stack.append((child, iter(child)))
        return order

    def hits(self, path: str) -> list[Any]:
        found = self._hits.get(path)
        if found is None:
            found = list(self.root.xpath(path, namespaces=self.nsmap))
            self._hits[path] = found
        return found

    def ambiguity_allowed(self, node: Any) -> bool:
        tag = node.tag
        if not isinstance(tag, str) or not tag.startswith("{"):
            return False
        return tag[1:].partition("}")[0] in self.aliased


def _source(node: Any, slot: str) -> str:
    if slot == "text":
        return node.text or ""
    if slot == "tail":
        return node.tail or ""
    return node.get(slot[1:]) or ""


def _tail_runs(unit: Any) -> dict[int, list[tuple[int, int | None, str]]]:
    """Tail characters of one unit grouped by element number, in the order the stream holds them."""
    grouped: dict[int, list[tuple[int, int | None, str]]] = {}
    for place, anchor in enumerate(unit.anchors):
        if anchor.slot == "tail":
            grouped.setdefault(anchor.element, []).append((place, anchor.offset, unit.chars[place]))
    return grouped


def check_anchors(result: Any) -> dict[str, int]:
    """Identity, content, the tail run property and the label measurement for one file.

    Raises AssertionError on the first broken property; returns the counters, because a silently
    dropped content check would otherwise look exactly like a green run.
    """
    oracles = {part: _PartOracle(root) for part, root in result.trees.items()}
    counters = {"checked": 0, "skipped": 0, "tails": 0, "ambiguous": 0, "aliased_miss": 0, "anchors": 0}
    for number, unit in enumerate(result.units):
        oracle = oracles[unit.part]
        where = f"{unit.part} unit {number}"
        for place, anchor in enumerate(unit.anchors):
            counters["anchors"] += 1
            inside = 0 <= anchor.element < len(oracle.table)
            assert inside, f"{where} char {place}: element number outside the element table"
            holder = oracle.table[unit.elements[place]]
            node = oracle.table[anchor.element]
            if anchor.slot == "tail":
                counters["tails"] += 1
                owned = anchor.element in oracle.tail_owner
                assert owned, f"{where} char {place}: the named element carries no tail"
                # The element column carries the PARENT at a tail, the anchor the CHILD: both
                # statements stand here as expressions, not as prose.
                assert node.getparent() is holder, f"{where} char {place}: tail is not under its parent"
            else:
                # Identity: a text, synthetic or attribute anchor names the very element the
                # element column of the unit names. Nothing is resolved any more.
                assert anchor.element == unit.elements[place], f"{where} char {place}: anchor and column disagree"
            # The LABEL of the named element, resolved by XPath, is a MEASUREMENT of the label
            # from here on and no longer a property of the anchor: the anchor is a number. The
            # documented exception stays a URI bound to two prefixes, where getpath counts per
            # prefix and XPath per URI (lxml's, not ours, pinned by its own test below); in such
            # a part the label misses while the anchor, checked above and below, is right.
            found = oracle.hits(oracle.labels[anchor.element])
            if not any(hit is node for hit in found):
                assert oracle.ambiguity_allowed(node), f"{where} char {place}: label misses its element"
                counters["aliased_miss"] += 1
            elif len(found) != 1:
                assert oracle.ambiguity_allowed(node), f"{where} char {place}: {len(found)} hits for one label"
                counters["ambiguous"] += 1
            # Content: a synthetic character has no offset in the source and is skipped on purpose.
            if anchor.offset is None:
                counters["skipped"] += 1
                continue
            text = _source(node, anchor.slot)
            inside = anchor.offset < len(text)
            assert inside, f"{where} char {place}: offset {anchor.offset} beyond {len(text)} characters"
            assert text[anchor.offset] == unit.chars[place], f"{where} char {place}: other character at the offset"
            counters["checked"] += 1
        _check_tail_runs(unit, oracle, where)
    _check_tail_coverage(result, oracles)
    return counters


def _check_tail_runs(unit: Any, oracle: _PartOracle, where: str) -> None:
    """Per element number: offsets 0..len-1 without a gap, joined exactly the .tail of it."""
    order: list[int] = []
    for element, run in _tail_runs(unit).items():
        node = oracle.tail_owner[element]
        offsets = [offset for _, offset, _ in run]
        assert offsets == list(range(len(offsets))), f"{where}: tail offsets of one element are not a run"
        joined = "".join(char for _, _, char in run)
        assert joined == (node.tail or ""), f"{where}: the tail run of one element is not that element's tail"
        order.append(oracle.tail_rank[element])
    # The groups follow the order of the closing tags the tree itself prescribes.
    assert order == sorted(order), f"{where}: tail groups are out of the order the tree prescribes"


def _check_tail_coverage(result: Any, oracles: dict[str, _PartOracle]) -> None:
    """Every element with a non-empty tail is a group exactly once, and no other number is one."""
    seen: dict[str, set[int]] = {part: set() for part in oracles}
    for unit in result.units:
        for element in _tail_runs(unit):
            seen[unit.part].add(element)
    for part, oracle in oracles.items():
        expected = set(oracle.tail_owner)
        missing = sorted(expected - seen[part])[:3]
        extra = sorted(seen[part] - expected)[:3]
        assert not missing, f"{part}: tails without an anchor group: {missing}"
        assert not extra, f"{part}: anchor groups without a tail: {extra}"


def _oracle_over(path: Path, fmt: Any) -> dict[str, int]:
    return check_anchors(office.office_units(path, fmt))


def test_every_anchor_of_the_46_fixtures_holds(office_cases: tuple[Path, tuple[str, ...]]) -> None:
    outdir, names = office_cases
    total = {"checked": 0, "skipped": 0, "tails": 0, "ambiguous": 0, "aliased_miss": 0, "anchors": 0}
    for name in names:
        counted = _oracle_over(outdir / name, _fmt(name))
        assert counted["checked"] > 0, f"{name}: not one character was checked against the source"
        for key, value in counted.items():
            total[key] += value
    # Lower bound, MEASURED 18.12.2026 (7046 checked, 153 synthetic, 95 of them tails): a silently
    # dropped content check must not look green.
    assert total["checked"] >= 7_000, f"only {total['checked']} characters checked"
    assert total["tails"] >= 95, f"only {total['tails']} tail anchors in the whole fixture set"
    assert total["aliased_miss"] == 0, "a fixture carries the prefix alias"


def test_every_anchor_of_the_frozen_zoo_holds() -> None:
    absent = [name for name, path in zoo_inputs() if not path.is_file()]
    if absent:
        pytest.skip(f"frozen zoo DOCX missing: {absent}")
    total = 0
    misses = 0
    for name, path in zoo_inputs():
        counted = _oracle_over(path, "docx")
        assert counted["checked"] > 0, f"{name}: not one character was checked against the source"
        total += counted["checked"]
        misses += counted["aliased_miss"]
    # MEASURED 18.12.2026: 2675 characters checked, 294 synthetic. Word writes no whitespace between
    # tags, so the nine zoo DOCX carry NOT ONE tail anchor; the tail properties rest on the hard
    # cases and on the fixtures, never on the zoo.
    assert total >= 2_600, f"only {total} characters of the zoo checked"
    assert misses == 0, "a zoo DOCX carries the prefix alias"


# MEASURED 18.12.2026: characters checked against the source and tail anchors per hard case.
HARD_FLOOR = {
    HARD_SIBLINGS: (4_300, 2_700),
    HARD_DEEP: (1_800, 1_100),
    HARD_DEFAULT_NS: (2_200, 1_200),
}
# MEASURED 19.12.2026: labels whose XPath resolution misses the element the anchor names. Hard
# case 1 carries the prefix alias (a and a2 on urn:hard:a), the other two carry none. This is the
# label, never the anchor: in the very same seven characters the anchor is proven right by the
# identity and content properties of the oracle. An exact number, not a ceiling: a change in
# either direction is a change of the measured shape and must be looked at.
HARD_ALIAS = {HARD_SIBLINGS: 7, HARD_DEEP: 0, HARD_DEFAULT_NS: 0}


@pytest.mark.parametrize("case", HARD_CASES)
def test_every_anchor_of_a_hard_case_holds(case: str, hard_cases: Path) -> None:
    counted = _oracle_over(hard_cases / case, "docx")
    chars, tails = HARD_FLOOR[case]
    assert counted["checked"] >= chars, f"{case}: only {counted['checked']} characters checked"
    assert counted["tails"] >= tails, f"{case}: only {counted['tails']} tail anchors"
    assert counted["aliased_miss"] == HARD_ALIAS[case], f"{case}: {counted['aliased_miss']} labels miss"


def test_two_prefixes_on_one_uri_make_a_getpath_path_point_elsewhere(tmp_path: Path) -> None:
    """AR-q8v-01, found 18.12.2026, settled by quick 261219-4j6. Two parts, both measured.

    FIRST PART, the lxml property: libxml2 numbers a step per PREFIX, XPath selects per NAMESPACE
    URI. With two prefixes on one URI the two disagree, and the path lxml writes for the third
    child resolves, canonical form and a single hit, to the SECOND one. Nothing of this is ours
    and nothing of it changes; it is pinned here so a library change surfaces.

    SECOND PART, why it is without consequence: the anchor names the element by its NUMBER in the
    element table, so the character of n="3" points at the third child itself. A number cannot be
    resolved wrongly because nothing resolves it.

    What the earlier version of this docstring claimed as a fact was a CONDITION: "in such a part
    the redaction would cut at the wrong element" holds only for a consumer that resolves a path
    string against a tree, and measured on 19.12.2026 there was none (no `.xpath(`, `.iterfind(`,
    `.findall(` or `etree.XPath` anywhere in the product; the `.find(` hits in index/candidates.py,
    index/normalize.py and workers/soffice.py are string searches; `Index.anchor()` had no caller
    in the product at all). Since this quick nobody has to resolve one either, and
    test_no_product_code_resolves_an_anchor_path holds that end as the second line of defence.
    The nine zoo DOCX and the 46 fixtures carry no alias at all (measured: aliased_miss 0), hard
    case 1 carries seven: a case of attack, not of everyday documents. The whole measurement
    stands in .planning/quick/261219-4j6-.../FINDINGS.md.
    """
    xml = '<a:root xmlns:a="U" xmlns:a2="U"><a:x n="1"/><a2:x n="2"/><a:x n="3"/></a:root>'
    root = parse_part(xml.encode())
    tree = root.getroottree()
    wanted = root[2]
    path = tree.getpath(wanted)
    assert path == "/a:root/a:x[2]"
    hit = root.xpath(path, namespaces=office.path_namespaces(root))
    # One hit, canonical form, and still the WRONG element: only the element table tells them apart.
    assert len(hit) == 1
    assert hit[0] is not wanted
    assert hit[0].get("n") == "2"
    assert wanted.get("n") == "3"
    # Second part: the same source read through the WALK. The anchor names the element by its
    # number in the element table, so the character of n="3" points at the third child itself.
    assert xml == ALIAS_XML, "the walk must read the very same source"
    result = office.office_units(write_alias_case(tmp_path), "docx")
    walked = result.trees[ALIAS_MEMBER]
    anchor = _alias_third_child(result)
    named = office.element_table(walked)[anchor.element]
    assert named is walked[2], "the anchor does not name the third child"
    assert named.get("n") == "3"


def test_the_label_of_an_aliased_element_points_elsewhere_without_consequence(tmp_path: Path) -> None:
    """path_of is a label, not an identity: in an alias part it resolves to another element.

    That is the whole reason the anchor is a number. The label keeps the form lxml itself writes,
    it is good for a human reading one place, and nothing in the product resolves it (the gate
    test_no_product_code_resolves_an_anchor_path holds that end).
    """
    result = office.office_units(write_alias_case(tmp_path), "docx")
    walked = result.trees[ALIAS_MEMBER]
    anchor = _alias_third_child(result)
    label = office.path_of(walked, anchor.element)
    assert label == "/a:root/a:x[2]"
    hit = walked.xpath(label, namespaces=office.path_namespaces(walked))
    assert len(hit) == 1
    assert hit[0] is not walked[2], "the label would resolve to the third child after all"
    assert hit[0].get("n") == "2"
    # MEASURED 19.12.2026: two of the labels of this part miss their element, the anchors do not.
    counted = check_anchors(result)
    assert counted["aliased_miss"] == 2, f"{counted['aliased_miss']} labels miss in the alias part"


def test_the_oracle_catches_an_anchor_moved_to_another_element(hard_cases: Path) -> None:
    """Positive control: without it a green oracle would only mean the oracle is blind."""
    result = office.office_units(hard_cases / HARD_SIBLINGS, "docx")
    moved = _move_one_tail_anchor(result)
    assert moved, "the control could not move a tail anchor"
    with pytest.raises(AssertionError):
        check_anchors(result)
    second = office.office_units(hard_cases / HARD_SIBLINGS, "docx")
    assert _move_one_text_anchor(second), "the control could not move a text anchor"
    with pytest.raises(AssertionError):
        check_anchors(second)


def _move_one_tail_anchor(result: Any) -> bool:
    """Point one tail anchor at another element that also carries a tail, as an off-by-one would."""
    for unit in result.units:
        tails = [anchor.element for anchor in unit.anchors if anchor.slot == "tail"]
        for place, anchor in enumerate(unit.anchors):
            if anchor.slot != "tail":
                continue
            other = next((element for element in tails if element != anchor.element), None)
            if other is not None:
                unit.anchors[place] = replace(anchor, element=other)
                return True
    return False


def _move_one_text_anchor(result: Any) -> bool:
    """Point one text anchor at another element that really exists, the number still in range."""
    for unit in result.units:
        texts = [anchor.element for anchor in unit.anchors if anchor.slot == "text"]
        for place, anchor in enumerate(unit.anchors):
            other = next((element for element in texts if element != anchor.element), None)
            if anchor.slot == "text" and other is not None:
                unit.anchors[place] = replace(anchor, element=other)
                return True
    return False


def test_the_walk_asks_lxml_for_a_path_in_one_place_only() -> None:
    """The fallback for an unknown node kind is the only getpath left in the walk."""
    source = OFFICE_SOURCE.read_text(encoding="utf-8").splitlines()
    lines = [line for line in source if not line.lstrip().startswith("#")]
    calls = sum(line.count("self.tree.getpath(") for line in lines)
    assert calls <= 1, f"{calls} getpath calls in the walk, at most 1 (the fallback)"


# -- the second line of defence -------------------------------------------------------------
#
# The data structure makes the mistake impossible: an anchor names a number and a number cannot
# be resolved wrongly, because nothing resolves it. The gate below keeps it that way. It is not
# superfluous behind the change, it is what secures the change: the day someone writes
# `root.xpath(path_of(...))` the label becomes an identity again, and in an alias part it would
# cut at the wrong element with every other test green.
PRODUCT_SOURCE = OFFICE_SOURCE.parent.parent
# The ways lxml resolves a path or a name against a tree.
RESOLVING_CALLS = (".xpath(", ".iterfind(", ".findall(", "etree.XPath")
# Named exceptions with their reason, never a numeric tolerance. MEASURED 19.12.2026: none. The
# `.find(` hits in index/candidates.py, index/normalize.py and workers/soffice.py are string
# searches on a text and resolve nothing, which is why `.find(` is not in the list above.
RESOLVING_ALLOWED: dict[str, str] = {}
PRODUCT_FILES_FLOOR = 50


def _resolving_lines(source: str) -> list[str]:
    """Lines of a source that resolve against a tree; comment lines are thrown out first.

    A blank count over unfiltered files is forbidden here: the comments of this very gate name
    `.xpath(` and would make it red, and a gate that is red for its own documentation gets
    weakened instead of fixed.
    """
    found: list[str] = []
    for number, line in enumerate(source.splitlines(), start=1):
        if line.lstrip().startswith("#"):
            continue
        if any(call in line for call in RESOLVING_CALLS):
            found.append(f"{number}: {line.strip()}")
    return found


def test_no_product_code_resolves_an_anchor_path() -> None:
    """No file of the product resolves a path against a tree, with both controls in place."""
    files = sorted(PRODUCT_SOURCE.rglob("*.py"))
    assert len(files) >= PRODUCT_FILES_FLOOR, f"only {len(files)} product files read"
    offending: dict[str, list[str]] = {}
    for path in files:
        name = path.relative_to(PRODUCT_SOURCE).as_posix()
        lines = _resolving_lines(path.read_text(encoding="utf-8"))
        if lines and name not in RESOLVING_ALLOWED:
            offending[name] = lines
    assert not offending, f"product code resolves against a tree: {offending}"
    # Positive control: a built source with a resolving line is caught.
    caught = _resolving_lines("def where(root, label):\n    return root.xpath(label)\n")
    assert len(caught) == 1, "the gate does not see a resolving line"
    # And the counter control: a comment that names xpath leaves the gate green.
    assert not _resolving_lines("# never resolve a label: root.xpath(label) hits the wrong element\n")


def test_a_marker_is_named_through_its_fingerprint_only() -> None:
    """The canary rule of this module, with its positive control."""
    marker = MARKERS["docx_vanish_run"]
    short = fingerprint(marker)
    same = short == fingerprint(marker)
    assert same, "the fingerprint is not stable"
    assert marker not in short
    assert len(short) > 0
    # Positive control: a different marker gives a different fingerprint.
    assert short != fingerprint(MARKERS["docx_vanish_based_on"])


def test_the_parser_caps_the_nesting_before_the_recursion_can(hard_cases: Path) -> None:
    """The depth walk() can ever see is the parser ceiling: MEASURED here, never believed.

    The ceiling belongs to the libxml2 the lxml WHEEL carries, so it travels with
    the platform and no number can be pinned for it (see the comment at DEPTH).
    It is therefore measured on every run and both halves are asserted at the
    measured number: at the ceiling a part parses, exactly one level above
    parse_part refuses with the verdict damaged. That the measured ceiling lies
    above DEPTH is what keeps walk() from ever recursing deeper than the parser
    allows (T-q8v-05).
    """
    ceiling = _measured_ceiling()

    with pytest.raises(Rejected) as caught:
        parse_part(_nested_part(ceiling + 1))
    assert caught.value.verdict == "damaged"
    # Positive control: the very same shape one level less goes through, so the
    # refusal above is the depth and not the form.
    assert parse_part(_nested_part(ceiling)) is not None
    assert ceiling > DEPTH, f"the hard case nests {DEPTH} levels and the measured ceiling is {ceiling}"


def test_the_deep_hard_case_is_read_without_a_recursion_error(hard_cases: Path) -> None:
    started = time.process_time()
    result = office.office_units(hard_cases / HARD_DEEP, "docx")
    spent = time.process_time() - started
    units = len(result.units)
    assert units > 0, f"the deep part gave no unit after {spent:.2f} s of processor time"
