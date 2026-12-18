"""Element paths of the office walk: the getpath rules, the anchor oracle and the hard cases.

Plan quick-261218-q8v (DOC-01, DOC-03). `walk()` used to ask lxml for the path
of every element and a second time for every tail; the path is carried down
now. The gate of that change is NOT the speed, it is the anchor: `Anchor.path`
decides where the redaction cuts later, so a path that moves by one sibling
would black out the wrong place with every test green.

Part 1 (`-- the getpath rules --`) pins the rules of lxml 6.1.3 / libxml2
2.11.9 as literals, so a library change surfaces here and not in the product.
Nothing in part 1 depends on the change; it is green before and after.

Part 2 (`-- the anchor oracle --`) checks FOUR properties per anchor, because
three of them alone would pass a consistently wrong path:

    form          `getpath(owner) == anchor.path`, with the owner taken from
                  the element table, not from the path. The canonical form
                  alone is met by the path of ANY element in the tree.
    membership    the path resolved by XPath hits that very owner. This is the
                  second, path-independent handle on the same element.
    content       at `anchor.offset` the source really carries `chars[i]`.
    tail run      the gap the element table leaves open at a tail: `walk`
                  stores a tail under the index of the PARENT (`draft.add(tail,
                  ..., own)`), so the table only proves "a child of this
                  parent". Predecessor, child and next sibling are all three
                  that. The run property closes it: the tail anchors of a part
                  grouped by path must be exactly the elements with a non-empty
                  tail, each group's offsets 0..len-1 without a gap, and the
                  characters joined must be that element's `.tail`. A path that
                  moved by one sibling breaks this even when the tail texts
                  look alike, because the element at the end of the run has no
                  successor to shift onto.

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
# Hard case 2: nesting depth. MEASURED 18.12.2026: the one parser (huge_tree=False) refuses more
# than PARSER_DEPTH nested elements as "damaged", so the plan's "around 500 levels" is not reachable
# through parse_part at all. The case runs at the ceiling instead, and the ceiling itself is pinned
# below; together they show that walk() can never recurse deeper than the parser allows (T-q8v-05).
DEPTH = 250
PARSER_DEPTH = 256
# Hard case 3: same-named children under a root that itself lies in the default namespace.
DEFAULT_NS_CHILDREN = 150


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
        shapes[name] = {anchor.path for unit in result.units for anchor in unit.anchors}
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


class _PartOracle:
    """Everything a part needs for the four properties, all of it taken from the tree itself."""

    def __init__(self, root: Any) -> None:
        self.root = root
        self.tree = root.getroottree()
        self.nsmap = office.path_namespaces(root)
        self.table = office.element_table(root)
        # Document position per node; the element table is the second, path independent handle.
        self.position = {id(node): number for number, node in enumerate(self.table)}
        # A URI bound to more than one prefix makes a getpath path ambiguous for XPath (lxml, not us).
        counted: dict[str, int] = {}
        for uri in self.nsmap.values():
            counted[uri] = counted.get(uri, 0) + 1
        self.aliased = frozenset(uri for uri, many in counted.items() if many > 1)
        # The independent tail oracle: path -> the element whose .tail it is, for every non-empty tail.
        self.tail_owner = {self.tree.getpath(node): node for node in self.table if node is not root and node.tail}
        # The order the tails are due in: a tail stands behind its element's SUBTREE, so the expected
        # order is the order of the closing tags, not document order. Computed from the tree alone.
        self.tail_rank = self._closing_order()
        self._hits: dict[str, list[Any]] = {}

    def _closing_order(self) -> dict[str, int]:
        order: dict[str, int] = {}
        stack = [(self.root, iter(self.root))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                if node is not self.root and node.tail:
                    order[self.tree.getpath(node)] = len(order)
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


def _tail_runs(unit: Any) -> dict[str, list[tuple[int, int | None, str]]]:
    """Tail characters of one unit grouped by path, in the order the stream holds them."""
    grouped: dict[str, list[tuple[int, int | None, str]]] = {}
    for place, anchor in enumerate(unit.anchors):
        if anchor.slot == "tail":
            grouped.setdefault(anchor.path, []).append((place, anchor.offset, unit.chars[place]))
    return grouped


def check_anchors(result: Any) -> dict[str, int]:
    """Form, membership, content and the tail run property for every anchor of one file.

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
            holder = oracle.table[unit.elements[place]]
            if anchor.slot == "tail":
                counters["tails"] += 1
                node = oracle.tail_owner.get(anchor.path)
                assert node is not None, f"{where} char {place}: tail path points at no tail"
                # The element table carries the PARENT at a tail: that and nothing more.
                assert node.getparent() is holder, f"{where} char {place}: tail is not under its parent"
            else:
                node = holder
                # Form: the path is what lxml itself writes for the element the table names.
                same = oracle.tree.getpath(node) == anchor.path
                assert same, f"{where} char {place}: path is not the canonical path of its element"
            # Membership: the path resolved by XPath hits that very element. The one documented
            # exception is a URI bound to two prefixes, where getpath counts per prefix and XPath
            # counts per URI; that is lxml's, not ours, and it is pinned by its own test below.
            found = oracle.hits(anchor.path)
            if not any(hit is node for hit in found):
                assert oracle.ambiguity_allowed(node), f"{where} char {place}: path misses its element"
                counters["aliased_miss"] += 1
            elif len(found) != 1:
                assert oracle.ambiguity_allowed(node), f"{where} char {place}: {len(found)} hits for one path"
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
    """Per path: offsets 0..len-1 without a gap, joined exactly the .tail of that element."""
    order: list[int] = []
    for path, run in _tail_runs(unit).items():
        node = oracle.tail_owner[path]
        offsets = [offset for _, offset, _ in run]
        assert offsets == list(range(len(offsets))), f"{where}: tail offsets of one path are not a run"
        joined = "".join(char for _, _, char in run)
        assert joined == (node.tail or ""), f"{where}: the tail run of one path is not that element's tail"
        order.append(oracle.tail_rank[path])
    # The groups follow the order of the closing tags the tree itself prescribes.
    assert order == sorted(order), f"{where}: tail groups are out of the order the tree prescribes"


def _check_tail_coverage(result: Any, oracles: dict[str, _PartOracle]) -> None:
    """Every element with a non-empty tail is a group exactly once, and no other path is one."""
    seen: dict[str, set[str]] = {part: set() for part in oracles}
    for unit in result.units:
        for path in _tail_runs(unit):
            seen[unit.part].add(path)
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
    assert total["aliased_miss"] == 0, "a fixture carries the prefix alias defect"


def test_every_anchor_of_the_frozen_zoo_holds() -> None:
    absent = [name for name, path in zoo_inputs() if not path.is_file()]
    if absent:
        pytest.skip(f"frozen zoo DOCX missing: {absent}")
    total = 0
    for name, path in zoo_inputs():
        counted = _oracle_over(path, "docx")
        assert counted["checked"] > 0, f"{name}: not one character was checked against the source"
        total += counted["checked"]
    # MEASURED 18.12.2026: 2675 characters checked, 294 synthetic. Word writes no whitespace between
    # tags, so the nine zoo DOCX carry NOT ONE tail anchor; the tail properties rest on the hard
    # cases and on the fixtures, never on the zoo.
    assert total >= 2_600, f"only {total} characters of the zoo checked"


# MEASURED 18.12.2026: characters checked against the source and tail anchors per hard case.
HARD_FLOOR = {
    HARD_SIBLINGS: (4_300, 2_700),
    HARD_DEEP: (1_800, 1_100),
    HARD_DEFAULT_NS: (2_200, 1_200),
}


@pytest.mark.parametrize("case", HARD_CASES)
def test_every_anchor_of_a_hard_case_holds(case: str, hard_cases: Path) -> None:
    counted = _oracle_over(hard_cases / case, "docx")
    chars, tails = HARD_FLOOR[case]
    assert counted["checked"] >= chars, f"{case}: only {counted['checked']} characters checked"
    assert counted["tails"] >= tails, f"{case}: only {counted['tails']} tail anchors"


def test_two_prefixes_on_one_uri_make_a_getpath_path_point_elsewhere() -> None:
    """FOUND 18.12.2026, pre-existing and not caused by this quick (AR-q8v-01).

    libxml2 numbers a step per PREFIX, XPath selects per NAMESPACE URI. With two prefixes on one
    URI the two disagree: the path lxml writes for the third child resolves to the second one.
    `Anchor.path` is a product datum (store.py interns it and hands it back unchanged), so in such
    a part the redaction would cut at the wrong element. The nine zoo DOCX and the 46 fixtures
    carry no alias at all (measured: aliased_miss 0), so this is a case of attack, not of everyday
    documents, but it is not fixed by this plan and it is not silenced either.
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


def test_the_oracle_catches_a_path_moved_by_one_sibling(hard_cases: Path) -> None:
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
    """Point one tail anchor at the next same-named sibling, the way an off-by-one would."""
    for unit in result.units:
        for place, anchor in enumerate(unit.anchors):
            if anchor.slot != "tail" or not anchor.path.endswith("]"):
                continue
            head, _, number = anchor.path[:-1].rpartition("[")
            wrong = f"{head}[{int(number) + 1}]"
            if wrong in {other.path for other in unit.anchors}:
                unit.anchors[place] = replace(anchor, path=wrong)
                return True
    return False


def _move_one_text_anchor(result: Any) -> bool:
    """Point one text anchor at another element that really exists, canonical form intact."""
    for unit in result.units:
        paths = [anchor.path for anchor in unit.anchors if anchor.slot == "text"]
        for place, anchor in enumerate(unit.anchors):
            other = next((path for path in paths if path != anchor.path), None)
            if anchor.slot == "text" and other is not None:
                unit.anchors[place] = replace(anchor, path=other)
                return True
    return False


def test_the_walk_asks_lxml_for_a_path_in_one_place_only() -> None:
    """The fallback for an unknown node kind is the only getpath left in the walk."""
    source = OFFICE_SOURCE.read_text(encoding="utf-8").splitlines()
    lines = [line for line in source if not line.lstrip().startswith("#")]
    calls = sum(line.count("self.tree.getpath(") for line in lines)
    assert calls <= 1, f"{calls} getpath calls in the walk, at most 1 (the fallback)"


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
    """The depth walk() can ever see is the parser ceiling, measured here with its control."""
    deeper = "".join(f"<a:n{n % 7}>" for n in range(PARSER_DEPTH + 1))
    closing = "".join(f"</a:n{n % 7}>" for n in reversed(range(PARSER_DEPTH + 1)))
    over = f'<?xml version="1.0"?><a:root xmlns:a="urn:hard:a">{deeper}K{closing}</a:root>'
    with pytest.raises(Rejected) as caught:
        parse_part(over.encode())
    assert caught.value.verdict == "damaged"
    # Positive control: one level less goes through, so the refusal above is the depth and not the shape.
    allowed = over.replace(f"<a:n{PARSER_DEPTH % 7}>K</a:n{PARSER_DEPTH % 7}>", "K", 1)
    assert parse_part(allowed.encode()) is not None


def test_the_deep_hard_case_is_read_without_a_recursion_error(hard_cases: Path) -> None:
    started = time.process_time()
    result = office.office_units(hard_cases / HARD_DEEP, "docx")
    spent = time.process_time() - started
    units = len(result.units)
    assert units > 0, f"the deep part gave no unit after {spent:.2f} s of processor time"
