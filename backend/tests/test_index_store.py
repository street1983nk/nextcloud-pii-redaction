"""The column store of the position index (plan 03-05, DOC-01, D-03-03).

The index lives only in work/<job>/index; children write and read it, the
server never calls load(). The texts here are neutral words, no canary.
"""

import ast
import json
import math
import stat
import struct
from array import array
from pathlib import Path

import pytest

from pii_redaction_backend import config
from pii_redaction_backend.index import store
from pii_redaction_backend.index.model import Anchor, Origin, PageInfo, Visibility
from pii_redaction_backend.index.normalize import join_units
from pii_redaction_backend.index.store import IndexWriter, Unit, UnitKind, append_unit, load, new_unit

ENGINE = {"pymupdf": "2.1", "mupdf": "1.28.6"}
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
PAGES = [
    PageInfo(n=1, width_pt=595.0, height_pt=842.0, rotation=0, matrix=IDENTITY),
    PageInfo(n=2, width_pt=595.0, height_pt=842.0, rotation=90, matrix=(0.0, 1.0, -1.0, 0.0, 842.0, 0.0)),
]
NEUTRAL = "Probe Wort"


def _page_unit(uid: int, text: str, page: int = 1, kind: UnitKind = UnitKind.PAGE) -> Unit:
    boxes: list[tuple[float, float, float, float] | None] = []
    for number, ch in enumerate(text):
        boxes.append(None if ch == "\n" else (10.0 + number * 5, 20.0, 15.0 + number * 5, 30.0))
    origin = Origin.OCR if kind is UnitKind.OCR else Origin.PAGE
    return new_unit(
        uid,
        kind,
        page,
        None,
        text,
        boxes=boxes,
        origins=[origin] * len(text),
        vis=[int(Visibility.WHITE | Visibility.TINY) if ch == "x" else 0 for ch in text],
        words=[number // 3 for number in range(len(text))],
    )


# The element tables of the two parts of the written index; the anchors below lie inside them.
MAIN_ELEMENTS = 9
SECOND_ELEMENTS = 2
FIRST_ANCHOR = Anchor("word/document.xml", MAIN_ELEMENTS - 1, "text", 0)
SECOND_ANCHOR = Anchor("p", 0, "@a", None)


def _write(directory: Path) -> Path:
    with IndexWriter(directory, fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        writer.add_unit(_page_unit(0, "Ab x\nCd"))
        writer.part_code("word/document.xml", elements=MAIN_ELEMENTS)
        writer.part_code("p", elements=SECOND_ELEMENTS)
        codes = writer.anchor_codes([FIRST_ANCHOR, SECOND_ANCHOR])
        writer.add_unit(
            new_unit(
                1,
                UnitKind.XML,
                None,
                0,
                "Ef",
                boxes=None,
                origins=[Origin.XML, Origin.XML],
                vis=[0, int(Visibility.HIDDEN_STYLE)],
                anchors=codes,
            )
        )
    return directory


@pytest.fixture
def written(tmp_path: Path) -> Path:
    return _write(tmp_path / "index")


def _columns(unit: Unit) -> tuple[object, ...]:
    """A unit as comparable values; boxes as bytes, because NaN is not equal to itself."""
    anchor = None if unit.anchor is None else unit.anchor.tobytes()
    columns = (unit.codes, unit.box, unit.origin, unit.vis, unit.word)
    return (unit.uid, unit.kind, unit.page, unit.part, *(c.tobytes() for c in columns), anchor)


def _header(directory: Path) -> dict:
    return json.loads((directory / "header.json").read_text(encoding="ascii"))


def _put_header(directory: Path, header: dict) -> None:
    (directory / "header.json").write_text(json.dumps(header), encoding="ascii")


# -- round trip -------------------------------------------------------------------------------------


def test_round_trip_over_all_columns(written: Path) -> None:
    index = load(written)
    assert index.fmt == "pdf"
    assert index.source == "original"
    assert index.engine == ENGINE
    assert index.pages == tuple(PAGES)
    first, second = index.units
    expected = _page_unit(0, "Ab x\nCd")
    assert _columns(first) == _columns(expected)
    assert first.text() == "Ab x\nCd"
    assert math.isnan(first.box[16])
    assert second.kind is UnitKind.XML
    assert second.text() == "Ef"
    assert second.page is None
    assert second.part == 0
    assert all(math.isnan(v) for v in second.box)
    assert index.anchor(second, 0) == FIRST_ANCHOR
    assert index.anchor(second, 1) == SECOND_ANCHOR
    assert index.anchor(first, 0) is None
    # The number goes in and the very same number comes back out.
    returned = index.anchor(second, 0)
    assert returned is not None
    assert returned.element == MAIN_ELEMENTS - 1


def test_header_names_units_in_order_with_their_char_count(written: Path) -> None:
    header = _header(written)
    # The new truth of the key set, still an EQUALITY and no subset: `paths` is gone, `elements`
    # (one number per part) and `version` are in.
    assert set(header) == {"format", "source", "engine", "version", "pages", "units", "parts", "elements", "slots"}
    assert header["units"] == [
        {"id": 0, "kind": "page", "page": 1, "part": None, "chars": 7},
        {"id": 1, "kind": "xml", "page": None, "part": 0, "chars": 2},
    ]
    assert header["parts"] == ["word/document.xml", "p"]
    assert header["elements"] == [MAIN_ELEMENTS, SECOND_ELEMENTS]
    assert header["slots"] == ["text", "@a"]
    assert header["version"] == store.INDEX_FORMAT_VERSION


def test_the_anchor_column_stays_four_numbers_per_character(written: Path) -> None:
    """Four whole numbers per character, measured on the bytes on disk: the index grows by none."""
    assert (written / "u1.anc").stat().st_size == 2 * 4 * 4


def _old_format_header(directory: Path) -> dict:
    """A header the way the PREVIOUS format wrote it: with `paths`, without `version`.

    Not a synthetic object that merely lacks a key: every other key, value and order is the one of
    the old writer, and `paths` carries the path strings the old anchors interned.
    """
    header = _header(directory)
    header.pop("version")
    header.pop("elements")
    header["paths"] = ["/w:document/w:body/w:p[1]/w:r/w:t", "/q"]
    return header


def test_load_refuses_an_index_of_the_previous_format_at_the_version(written: Path) -> None:
    _put_header(written, _old_format_header(written))
    with pytest.raises(ValueError, match="index format version") as caught:
        load(written)
    # Named at the version, not through an unknown key and not through a column length.
    assert "key" not in str(caught.value)
    assert "column" not in str(caught.value)


@pytest.mark.parametrize("version", [1, 3, 0, -1, True, "2", None, 2.0])
def test_load_refuses_a_version_that_is_not_the_whole_number_two(written: Path, version: object) -> None:
    header = _header(written)
    header["version"] = version
    _put_header(written, header)
    with pytest.raises(ValueError, match="index format version"):
        load(written)


def test_the_positive_control_of_the_version_goes_through(written: Path) -> None:
    """The same header with the valid version and the new keys loads; the refusal is the version."""
    header = _header(written)
    assert header["version"] == 2
    _put_header(written, header)
    assert len(load(written).units) == 2


def test_load_refuses_an_element_number_outside_the_element_count_of_its_part(written: Path) -> None:
    path = written / "u1.anc"
    values = array("i", path.read_bytes())
    # Positive control at the upper edge first: the last valid number goes through.
    values[1] = MAIN_ELEMENTS - 1
    path.write_bytes(values.tobytes())
    assert len(load(written).units) == 2
    values[1] = MAIN_ELEMENTS
    path.write_bytes(values.tobytes())
    _refused(written, "anchor")


def test_load_refuses_a_part_number_outside_the_part_list_before_it_reads_the_elements(written: Path) -> None:
    """The part number FIRST: otherwise the element count of that part would be an IndexError."""
    path = written / "u1.anc"
    values = array("i", path.read_bytes())
    values[0] = 2
    path.write_bytes(values.tobytes())
    with pytest.raises(ValueError, match="anchor"):
        load(written)


@pytest.mark.parametrize(
    "elements",
    [
        [MAIN_ELEMENTS],
        [MAIN_ELEMENTS, SECOND_ELEMENTS, 3],
        [MAIN_ELEMENTS, "2"],
        [MAIN_ELEMENTS, -1],
        [MAIN_ELEMENTS, True],
    ],
)
def test_load_refuses_an_element_list_out_of_step_with_the_parts(written: Path, elements: object) -> None:
    header = _header(written)
    header["elements"] = elements
    _put_header(written, header)
    _refused(written, "elements")


def test_the_writer_refuses_an_anchor_of_a_part_that_was_never_announced(tmp_path: Path) -> None:
    with IndexWriter(tmp_path / "index", fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        with pytest.raises(ValueError, match="anchor part"):
            writer.anchor_codes([Anchor("word/unknown.xml", 0, "text", 0)])
        # Positive control: announced with its element count, the same anchor goes through.
        writer.part_code("word/unknown.xml", elements=1)
        assert len(writer.anchor_codes([Anchor("word/unknown.xml", 0, "text", 0)])) == 4
        writer.add_unit(_page_unit(0, "Ab"))


def test_the_writer_refuses_a_part_announced_twice_with_different_element_counts(tmp_path: Path) -> None:
    with IndexWriter(tmp_path / "index", fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        assert writer.part_code("word/document.xml", elements=4) == 0
        assert writer.part_code("word/document.xml", elements=4) == 0
        with pytest.raises(ValueError, match="part element count"):
            writer.part_code("word/document.xml", elements=5)
        writer.add_unit(_page_unit(0, "Ab"))


def test_written_files_are_the_header_and_the_columns(written: Path) -> None:
    names = sorted(p.name for p in written.iterdir())
    assert names == sorted(
        ["header.json"]
        + [f"u0.{s}" for s in ("chr", "box", "org", "vis", "wrd")]
        + [f"u1.{s}" for s in ("chr", "box", "org", "vis", "wrd", "anc")]
    )


@pytest.mark.linux
def test_folder_0700_and_files_0600(written: Path) -> None:
    assert stat.S_IMODE(written.stat().st_mode) == 0o700
    for path in written.iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_writer_refuses_an_existing_folder(tmp_path: Path) -> None:
    (tmp_path / "index").mkdir()
    with pytest.raises(FileExistsError):
        IndexWriter(tmp_path / "index", fmt="pdf", engine=ENGINE, pages=PAGES)


def test_codepoints_stand_as_utf32le(tmp_path: Path) -> None:
    directory = tmp_path / "index"
    with IndexWriter(directory, fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        writer.add_unit(_page_unit(0, f"{NEUTRAL} ü\U0001f600"))
    raw = (directory / "u0.chr").read_bytes()
    assert raw == f"{NEUTRAL} ü\U0001f600".encode("utf-32-le")
    # Basis of the volume check of 03-15: the ASCII search misses, the UTF-32LE search hits.
    assert NEUTRAL.encode("ascii") not in raw
    assert NEUTRAL.encode("utf-32-le") in raw


def test_floats_stand_little_endian(written: Path) -> None:
    raw = (written / "u0.box").read_bytes()
    assert raw[:4] == struct.pack("<f", 10.0)
    assert raw[:4] == b"\x00\x00\x20\x41"


def test_a_writer_without_close_leaves_no_loadable_index(tmp_path: Path) -> None:
    directory = tmp_path / "index"

    def aborted() -> None:
        with IndexWriter(directory, fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
            writer.add_unit(_page_unit(0, "Ab"))
            raise RuntimeError

    with pytest.raises(RuntimeError):
        aborted()
    assert not (directory / "header.json").exists()
    with pytest.raises(ValueError, match="header"):
        load(directory)


def test_writer_refuses_a_duplicate_unit_id(tmp_path: Path) -> None:
    with IndexWriter(tmp_path / "index", fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        writer.add_unit(_page_unit(0, "Ab"))
        with pytest.raises(ValueError, match="unit id"):
            writer.add_unit(_page_unit(0, "Cd"))


def test_writer_refuses_a_page_outside_the_page_list(tmp_path: Path) -> None:
    with IndexWriter(tmp_path / "index", fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        with pytest.raises(ValueError, match="page"):
            writer.add_unit(_page_unit(0, "Ab", page=3))
        writer.add_unit(_page_unit(1, "Ab"))


@pytest.mark.parametrize("fmt", ["PDF", "txt", ""])
def test_writer_refuses_an_unknown_format(tmp_path: Path, fmt: str) -> None:
    with pytest.raises(ValueError, match="format"):
        IndexWriter(tmp_path / "index", fmt=fmt, engine=ENGINE, pages=PAGES)


def test_new_unit_refuses_wrong_column_lengths() -> None:
    with pytest.raises(ValueError, match="column"):
        new_unit(0, UnitKind.PAGE, 1, None, "Ab", boxes=[None], origins=[Origin.PAGE] * 2, vis=[0, 0])
    with pytest.raises(ValueError, match="column"):
        new_unit(0, UnitKind.PAGE, 1, None, "Ab", boxes=[None, None], origins=[Origin.PAGE], vis=[0, 0])


def test_new_unit_refuses_anchors_outside_xml_and_xml_without_anchors() -> None:
    with pytest.raises(ValueError, match="anchor"):
        new_unit(
            0,
            UnitKind.PAGE,
            1,
            None,
            "A",
            boxes=[None],
            origins=[Origin.PAGE],
            vis=[0],
            anchors=array("i", [0, 0, 0, 0]),
        )
    with pytest.raises(ValueError, match="anchor"):
        new_unit(0, UnitKind.XML, None, 0, "A", boxes=None, origins=[Origin.XML], vis=[0])


# -- size ------------------------------------------------------------------------------------------


def test_max_index_bytes_starts_at_256_mib() -> None:
    assert store.MAX_INDEX_BYTES == config.MAX_INDEX_BYTES == 256 * 1024 * 1024


def _cap_reads(source: str) -> tuple[int, list[str]]:
    """How often a source reads MAX_INDEX_BYTES as a plain name, and every other way it uses the name."""
    plain = 0
    other: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id == "MAX_INDEX_BYTES":
            if isinstance(node.ctx, ast.Load):
                plain += 1
            else:
                other.append(f"line {node.lineno}: assigned")
        elif isinstance(node, ast.Attribute) and node.attr == "MAX_INDEX_BYTES":
            other.append(f"line {node.lineno}: attribute")
    return plain, other


def test_every_check_reads_the_cap_as_the_name_the_tests_replace() -> None:
    # The constant lives in config.py since plan 05-01 and store only binds the name. A check
    # that read config.MAX_INDEX_BYTES would pass by every monkeypatch below without going red.
    source = Path(store.__file__).read_text(encoding="utf-8")
    assert _cap_reads(source) == (5, [])
    # Self test on a falsified copy: one check reads the attribute and is named.
    falsified = source.replace("if size > MAX_INDEX_BYTES:", "if size > config.MAX_INDEX_BYTES:", 1)
    plain, other = _cap_reads(falsified)
    assert plain == 4
    assert len(other) == 1
    assert other[0].endswith("attribute")


def test_a_patched_cap_reaches_the_writer_and_the_loader(
    written: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unit = _page_unit(0, "A" * 20)
    # Positive control: under the real cap the same unit is taken and the same index loads.
    IndexWriter(tmp_path / "taken", fmt="pdf", engine=ENGINE, pages=PAGES).add_unit(unit)
    assert len(load(written).units) == 2

    monkeypatch.setattr(store, "MAX_INDEX_BYTES", 200)
    with pytest.raises(ValueError, match="size"):
        IndexWriter(tmp_path / "refused", fmt="pdf", engine=ENGINE, pages=PAGES).add_unit(unit)
    with pytest.raises(ValueError, match="size"):
        load(written)


def test_load_refuses_an_index_over_the_size_cap(written: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    total = sum(p.stat().st_size for p in written.iterdir())
    monkeypatch.setattr(store, "MAX_INDEX_BYTES", total - 1)
    with pytest.raises(ValueError, match="size") as caught:
        load(written)
    assert "Ab" not in str(caught.value)
    monkeypatch.setattr(store, "MAX_INDEX_BYTES", total)
    assert len(load(written).units) == 2


def test_writing_over_the_size_cap_stops_at_the_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(store, "MAX_INDEX_BYTES", 200)
    directory = tmp_path / "index"
    writer = IndexWriter(directory, fmt="pdf", engine=ENGINE, pages=PAGES)
    with pytest.raises(ValueError, match="size"):
        writer.add_unit(_page_unit(0, "A" * 20))
    assert not list(directory.glob("u0.*"))
    with pytest.raises(ValueError, match="size"):
        writer.close()
    assert not (directory / "header.json").exists()


# -- refusals of load ------------------------------------------------------------------------------


def _refused(directory: Path, match: str) -> None:
    with pytest.raises(ValueError, match=match) as caught:
        load(directory)
    message = str(caught.value)
    assert "Ab" not in message
    assert "Cd" not in message
    assert "document.xml" not in message


@pytest.mark.parametrize(("suffix", "change"), [("org", b"\x00"), ("box", b"\x00" * 4), ("chr", b"")])
def test_load_refuses_a_column_longer_than_the_header(written: Path, suffix: str, change: bytes) -> None:
    path = written / f"u0.{suffix}"
    data = path.read_bytes()
    path.write_bytes(data + change if change else data[:-4])
    _refused(written, "column")


def test_load_refuses_a_missing_column(written: Path) -> None:
    (written / "u1.anc").unlink()
    _refused(written, "column")


def test_load_refuses_a_wrong_char_count_in_the_header(written: Path) -> None:
    header = _header(written)
    header["units"][0]["chars"] = 6
    _put_header(written, header)
    _refused(written, "column")


@pytest.mark.parametrize("where", ["top", "unit", "page"])
def test_load_refuses_unknown_keys_in_the_header(written: Path, where: str) -> None:
    header = _header(written)
    target = {"top": header, "unit": header["units"][0], "page": header["pages"][0]}[where]
    target["extra"] = 1
    _put_header(written, header)
    _refused(written, "key")


def test_load_refuses_an_origin_outside_the_list(written: Path) -> None:
    path = written / "u0.org"
    data = bytearray(path.read_bytes())
    data[0] = len(Origin)
    path.write_bytes(bytes(data))
    _refused(written, "origin")


def test_load_refuses_visibility_bits_outside_the_list(written: Path) -> None:
    path = written / "u0.vis"
    values = array("H", path.read_bytes())
    values[0] = 0x8000
    path.write_bytes(values.tobytes())
    _refused(written, "visibility")


def test_load_refuses_a_half_missing_box(written: Path) -> None:
    path = written / "u0.box"
    values = array("f", path.read_bytes())
    values[0] = math.nan
    path.write_bytes(values.tobytes())
    _refused(written, "box")


def test_load_refuses_an_anchor_outside_the_lists(written: Path) -> None:
    path = written / "u1.anc"
    values = array("i", path.read_bytes())
    values[1] = 99
    path.write_bytes(values.tobytes())
    _refused(written, "anchor")


@pytest.mark.parametrize(
    ("field", "value"),
    [("format", "exe"), ("source", "sanitized"), ("kind", "image"), ("id", -1), ("id", True), ("page", 9)],
)
def test_load_refuses_values_outside_the_header_lists(written: Path, field: str, value: object) -> None:
    header = _header(written)
    if field in {"format", "source"}:
        header[field] = value
    else:
        header["units"][0][field] = value
    _put_header(written, header)
    _refused(written, field if field not in {"id", "kind"} else "unit")


def test_load_refuses_a_duplicate_unit_id_in_the_header(written: Path) -> None:
    header = _header(written)
    header["units"][1]["id"] = 0
    _put_header(written, header)
    _refused(written, "unit id")


def test_load_refuses_a_header_that_is_no_json_object(written: Path) -> None:
    (written / "header.json").write_text("[1]", encoding="ascii")
    _refused(written, "header")
    (written / "header.json").write_text('{"format": NaN}', encoding="ascii")
    _refused(written, "header")


# -- stream ----------------------------------------------------------------------------------------


def test_stream_joins_units_in_header_order_and_locates_raw_indices(tmp_path: Path) -> None:
    directory = tmp_path / "index"
    with IndexWriter(directory, fmt="pdf", engine=ENGINE, pages=PAGES) as writer:
        writer.add_unit(_page_unit(4, "Ab­c"))
        writer.add_unit(_page_unit(2, "De", page=2))
    index = load(directory)
    stream = index.stream()
    assert stream.text == "Abc\nDe"
    assert stream == join_units(["Ab­c", "De"])
    # Stream index 4 is "D": raw index 4, which is unit 2, raw 0.
    raw = stream.groups[4][0]
    unit, local = index.locate(raw)
    assert (unit.uid, local) == (2, 0)
    unit, local = index.locate(3)
    assert (unit.uid, local) == (4, 3)
    with pytest.raises(ValueError, match="raw"):
        index.locate(6)


# -- append_unit -----------------------------------------------------------------------------------


def test_two_appends_give_three_units_in_order(written: Path) -> None:
    append_unit(written, _page_unit(5, "Gh", kind=UnitKind.OCR))
    append_unit(written, _page_unit(3, "Ij", page=2, kind=UnitKind.OCR))
    index = load(written)
    assert [u.uid for u in index.units] == [0, 1, 5, 3]
    assert _columns(index.units[2]) == _columns(_page_unit(5, "Gh", kind=UnitKind.OCR))
    assert index.stream().text.endswith("\nGh\nIj")


def test_append_refuses_an_id_already_in_the_header(written: Path) -> None:
    before = (written / "header.json").read_bytes()
    with pytest.raises(ValueError, match="unit id"):
        append_unit(written, _page_unit(1, "Gh", kind=UnitKind.OCR))
    assert (written / "header.json").read_bytes() == before
    assert len(load(written).units) == 2


def test_append_counts_the_size_cap_over_all_units(written: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    total = sum(p.stat().st_size for p in written.iterdir())
    monkeypatch.setattr(store, "MAX_INDEX_BYTES", total + 60)
    before = (written / "header.json").read_bytes()
    with pytest.raises(ValueError, match="size"):
        append_unit(written, _page_unit(5, "G" * 4, kind=UnitKind.OCR))
    assert not list(written.glob("u5.*"))
    assert (written / "header.json").read_bytes() == before


def test_aborted_append_keeps_the_old_header_and_the_next_append_cleans_up(
    written: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = (written / "header.json").read_bytes()
    old = load(written)

    def boom(*_args: object) -> None:
        raise OSError("replace failed")

    with monkeypatch.context() as patch:
        patch.setattr(store.os, "replace", boom)
        with pytest.raises(OSError, match="replace failed"):
            append_unit(written, _page_unit(5, "Gh", kind=UnitKind.OCR))
    # The half unit stands as orphan columns; the header and the index are the old ones.
    assert list(written.glob("u5.*"))
    assert (written / "header.json").read_bytes() == before
    assert [_columns(u) for u in load(written).units] == [_columns(u) for u in old.units]
    # A stray orphan of another id is removed as well.
    (written / "u9.chr").write_bytes(b"\x00" * 4)
    append_unit(written, _page_unit(5, "Kl", kind=UnitKind.OCR))
    index = load(written)
    assert [u.uid for u in index.units] == [0, 1, 5]
    assert index.units[2].text() == "Kl"
    assert not (written / "u9.chr").exists()
    assert not (written / "header.json.tmp").exists()


def test_append_checks_the_page_against_the_page_list(written: Path) -> None:
    with pytest.raises(ValueError, match="page"):
        append_unit(written, _page_unit(5, "Gh", page=7, kind=UnitKind.OCR))
