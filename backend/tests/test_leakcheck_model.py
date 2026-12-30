"""The contracts of the leak checker (plan 05-05): what cannot be read is never clean.

The closed lists are written out here by hand; the code under test never supplies
an expected value. No message in this file shows a value of a request.
"""

import dataclasses
import inspect
import json
import typing
from enum import StrEnum
from typing import Any

import pytest

from pii_redaction_backend.leakcheck import model as m
from pii_redaction_backend.leakcheck.normalize import NormalizedText, normalize

A, B, C = "text_pypdf", "text_pdfminer", "text_pdfium"
RAW, PIXEL, IMAGES, OFFICE = "raw", "pixel", "embedded_images", "office_text"
PDF_LAYERS = (A, B, C, RAW, PIXEL, IMAGES)
OFFICE_LAYERS = (RAW, IMAGES, OFFICE)
SHA = "0" * 64
BOX = (10.0, 20.0, 60.0, 32.0)
MATRIX = (50.0, 0.0, 0.0, 12.0, 10.0, 20.0)
MODULES = ("json", "sys")
SECRET = "Mustermannsgeheimnis"  # noqa: S105 - a marker of this test, no password

WORDS = {
    "FileFormat": ["pdf", "docx", "odt"],
    "Mode": ["redact", "pseudonymize", "highest_security"],
    "Category": ["unclassified"],
    "Layer": [A, B, C, RAW, PIXEL, IMAGES, OFFICE],
    "Place": [
        "page_text",
        "metadata",
        "xmp",
        "attachment",
        "old_revision",
        "objstm",
        "annotation",
        "form_value",
        "outline",
        "page_label",
        "named_destination",
        "office_part",
        "image_pixels",
        "image_hidden",
        "orphan_stream",
    ],
    "Verdict": ["clean", "leak", "blind", "failed"],
    "StructureWord": [
        "annotation_present",
        "attachment_present",
        "old_revision",
        "orphan_content",
        "unverifiable",
        "encrypted",
        "unexpected_part",
    ],
    "UnreadableReason": [
        "filter_unknown",
        "stream_damaged",
        "stream_unknown",
        "limit_reached",
        "depth_reached",
        "glyph_gap",
        "revision_chain",
        "annotation_damaged",
        "part_unknown",
        "image_jpx",
        "image_ccitt",
        "image_jbig2",
        "image_colour",
        "image_vector",
        "image_format",
        "image_small",
        "image_unread",
        "image_inline",
        "pattern_content",
    ],
    "NoteWord": ["page_without_words", "image_without_words"],
    "FailureCause": [
        "timeout",
        "crash",
        "answer",
        "modules",
        "language",
        "wrong_hash",
        "file_changed",
        "time_exceeded",
        "judge",
    ],
    "PageKind": ["text", "image", "form", "drawing", "blank", "unread"],
    "ImageView": ["whole", "colour", "mask", "preview", "frame"],
    "ImageState": ["to_read", "uniform", "unverifiable"],
    "ImageWord": ["read", "no_words", "uniform", "unverifiable"],
    "EmptyState": ["confirmed", "without_words", "blind"],
    "FindingKind": ["value", "structure"],
    "MatchKind": ["exact", "fuzzy"],
    "OcrLanguage": ["deu", "eng", "fra"],
    "SearchForm": [
        "utf8",
        "utf16le",
        "utf16be",
        "latin1",
        "pdfdoc",
        "hex",
        "hex_spaced",
        "octal",
        "xml_entity",
        "tj_joined",
        "dehyphenated",
        "drawn",
    ],
    "OfficePart": [
        "main",
        "header",
        "footer",
        "footnote",
        "comment",
        "tracked",
        "glossary",
        "customxml",
        "docprops",
        "settings",
        "people",
        "media",
        "chart",
        "diagram",
        "embedding",
        "orphan",
    ],
}
LAYER_CAUSES = ("timeout", "crash", "answer", "modules", "language")
FREE_CAUSES = ("wrong_hash", "file_changed", "time_exceeded", "judge")


# --- builders -----------------------------------------------------------------------------


def expected_for(
    page_count: int, text_free: tuple[int, ...] = (), empty: tuple[int, ...] = (), wordless: tuple[int, ...] = ()
) -> tuple[Any, ...]:
    """The smallest control that covers every page of a PDF."""
    out = []
    for page in range(1, page_count + 1):
        if page in empty or page in wordless:
            continue
        layers = (PIXEL,) if page in text_free else (A, B, C, PIXEL)
        out.append(m.ExpectedValue(text="Anlage", layers=tuple(m.Layer(x) for x in layers), page=page))
    return tuple(out)


def value(text: str = SECRET, value_id: int = 0, accepted: tuple[Any, ...] = (), rejected: tuple[Any, ...] = ()) -> Any:
    return m.ForbiddenValue(
        value_id=value_id, category=m.Category.UNCLASSIFIED, text=text, accepted=accepted, rejected=rejected
    )


def request(**changes: Any) -> Any:
    """A valid request for a PDF of two pages, or for an office file with fmt=..."""
    fmt = m.FileFormat(changes.pop("fmt", "pdf"))
    office = fmt is not m.FileFormat.PDF
    page_count = changes.pop("page_count", 0 if office else 2)
    lists = {name: changes.pop(name, ()) for name in ("text_free_pages", "empty_pages", "wordless_pages")}
    if office:
        expected = (m.ExpectedValue(text="Anlage", layers=(m.Layer.OFFICE_TEXT,), page=None),)
    else:
        expected = expected_for(page_count, *lists.values())
    given = {
        "job_id": 7,
        "output_sha256": SHA,
        "fmt": fmt,
        "mode": m.Mode.REDACT,
        "values": (value(),),
        "source_words": 1,
        "expected": expected,
        "page_count": page_count,
        **lists,
        **changes,
    }
    return m.CheckRequest(**given)


def plan(**changes: Any) -> Any:
    return m.full_coverage(request(**changes))


def raw_page(page: int, kind: str = "text", glyphs: bool = True, image: bool = False, drawing: bool = False) -> Any:
    return m.RawPage(page=page, kind=m.PageKind(kind), has_glyphs=glyphs, has_image=image, has_drawing=drawing)


def raw_control(*pages: Any, damaged: int = 0, main_part: bool | None = None) -> Any:
    return m.StructureControl(page_count=len(pages), pages=pages, damaged_streams=damaged, main_part=main_part)


def structure(word: str, reason: str | None = None, page: int | None = None, count: int = 1) -> Any:
    return m.StructureCount(
        word=m.StructureWord(word),
        reason=None if reason is None else m.UnreadableReason(reason),
        page=page,
        count=count,
    )


def page_images(pages: tuple[int, ...], uniform: tuple[int, ...] = ()) -> tuple[Any, ...]:
    return tuple(
        m.PageImage(
            page=page,
            turn=turn,
            width=2480,
            height=3508,
            crop=(0.0, 0.0, 595.0, 842.0),
            rotation=0,
            uniform=page in uniform,
        )
        for page in pages
        for turn in (0, 90)
    )


def head(layer: str, page_count: Any = 2, **changes: Any) -> Any:
    """A head of a layer that ran and has nothing to report."""
    pages = tuple(range(1, page_count + 1))
    given: dict[str, Any] = {
        "layer": m.Layer(layer),
        "ok": True,
        "pages": (),
        "saw_text": (),
        "page_images": (),
        "images": (),
        "control": None,
        "control_image": None,
        "languages": (),
        "structure": (),
        "hits": (),
        "revisions": 0,
        "tool_version": "1.2.3",
        "loaded_modules": MODULES,
    }
    if layer in (A, B, C):
        given |= {"pages": pages, "saw_text": tuple(m.TextSeen(page=p, seen=True) for p in pages)}
    elif layer == OFFICE:
        given |= {"saw_text": (m.TextSeen(page=None, seen=True),)}
    elif layer == PIXEL:
        given |= {
            "pages": pages,
            "page_images": page_images(pages),
            "control_image": True,
            "languages": tuple(m.OcrLanguage),
        }
    elif layer == RAW:
        given |= {"pages": pages, "control": raw_control(*(raw_page(p) for p in pages)), "tool_version": None}
        if not page_count:
            given["control"] = raw_control(main_part=True)
    else:
        given |= {
            "control": m.ImageControl(image_count=0, unmatched=0),
            "control_image": True,
            "languages": tuple(m.OcrLanguage),
        }
    return m.LayerHead(**(given | changes))


def seen(*flags: bool) -> tuple[Any, ...]:
    return tuple(m.TextSeen(page=n, seen=flag) for n, flag in enumerate(flags, 1))


def image(number: int = 1, view: str = "whole", state: str = "to_read", **changes: Any) -> Any:
    """A picture of a PDF, drawn once on page 1."""
    given = {
        "number": number,
        "view": m.ImageView(view),
        "fmt": m.FileFormat.PDF,
        "width": 200,
        "height": 100,
        "placed": True,
        "state": m.ImageState(state),
        "reason": m.UnreadableReason.IMAGE_FORMAT if state == "unverifiable" else None,
        "readings": (reading(number * 10),) if state == "to_read" else (),
        "draws": (m.ImageDraw(page=1, matrix=MATRIX),),
    }
    return m.ImageRecord(**(given | changes))


def reading(number: int = 1, **changes: Any) -> Any:
    return m.ImageReading(**({"number": number, "turn": 0, "scale": 1, "border": 0} | changes))


def image_head(*records: Any, **changes: Any) -> Any:
    numbers = {record.number for record in records}
    control = m.ImageControl(image_count=len(numbers), unmatched=0)
    return head(IMAGES, **({"images": records, "control": control} | changes))


def outcome(number: int, word: str, view: str = "whole") -> Any:
    return m.ImageOutcome(number=number, view=m.ImageView(view), word=m.ImageWord(word))


def finding(**changes: Any) -> Any:
    given = {
        "kind": m.FindingKind.VALUE,
        "layer": m.Layer.TEXT_PYPDF,
        "page": 1,
        "rect": None,
        "value_id": 0,
        "structure": None,
        "reason": None,
        "match": m.MatchKind.EXACT,
        "score": 100.0,
        "place": m.Place.PAGE_TEXT,
        "digest": m.digest(SECRET),
        "count": 1,
    }
    return m.Finding(**(given | changes))


def structure_finding(word: str, reason: str | None = None, layer: str = RAW, page: int | None = None) -> Any:
    return structure(word, reason, page).to_finding(m.Layer(layer))


def note(word: str, page: int | None) -> Any:
    return m.PageNote(word=m.NoteWord(word), page=page)


def judge(of_plan: Any, unmet: tuple[tuple[str, int | None], ...] = (), **changes: Any) -> Any:
    """The answer of a judge that met every control but the named ones."""
    controls = tuple(
        m.Control(layer=layer, page=page, met=(layer, page) not in unmet) for layer, page in of_plan.control_points()
    )
    notes = tuple(note("page_without_words", page) for page in of_plan.wordless_pages)
    given = {"findings": (), "controls": controls, "notes": notes, "images": (), "loaded_modules": MODULES}
    return m.JudgeAnswer(**(given | changes))


def answers(of_plan: Any, judged: Any, **heads: Any) -> Any:
    """All heads of a plan; a named one replaces the healthy head of its layer, None removes it."""
    out = []
    for planned in of_plan.layers:
        chosen = heads.get(planned.layer.value, ...)
        if chosen is ...:
            chosen = head(planned.layer.value, of_plan.page_count)
        if chosen is not None:
            out.append(chosen)
    return m.Answers(heads=tuple(out), judge=judged)


# --- closed lists -------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(WORDS))
def test_word_list_is_exactly_the_one_of_the_plan(name: str) -> None:
    kind = getattr(m, name)
    assert issubclass(kind, StrEnum)
    assert [word.value for word in kind] == WORDS[name]


def test_every_word_list_of_the_module_is_checked_here() -> None:
    here = {
        name
        for name, kind in vars(m).items()
        if inspect.isclass(kind) and issubclass(kind, StrEnum) and kind is not StrEnum
    }
    assert here == set(WORDS)


@pytest.mark.parametrize("name", sorted(WORDS))
def test_unknown_word_and_no_word_raise(name: str) -> None:
    kind = getattr(m, name)
    with pytest.raises(ValueError, match="probably"):
        kind("probably")
    with pytest.raises(TypeError):
        kind()


def test_every_reason_fits_into_its_column() -> None:
    assert max(len(reason) for reason in m.UnreadableReason) <= 32


def test_only_page_text_and_image_pixels_are_visible() -> None:
    assert {place.value for place in m.Place if m.is_visible(place)} == {"page_text", "image_pixels"}
    assert not m.is_visible(m.Place.ORPHAN_STREAM)
    assert not m.is_visible(m.Place.IMAGE_HIDDEN)


@pytest.mark.parametrize("place", [None, "", "somewhere", 3, ["page_text"]])
def test_no_place_and_an_unknown_place_are_not_visible(place: object) -> None:
    assert not m.is_visible(place)


# --- the request --------------------------------------------------------------------------


def test_a_covered_request_can_be_built() -> None:
    assert request().page_count == 2
    assert request(fmt="docx").page_count == 0
    assert request(values=(), source_words=0).searched_words == 0


def test_rule_1_office_text_needs_exactly_one_value_without_a_page() -> None:
    one = m.ExpectedValue(text="Anlage", layers=(m.Layer.OFFICE_TEXT,), page=None)
    for expected in ((), (one, one), (dataclasses.replace(one, page=1),)):
        with pytest.raises(ValueError, match="office_text"):
            request(fmt="odt", expected=expected)
    assert request(fmt="odt", expected=(one,))


@pytest.mark.parametrize("layer", [RAW, IMAGES])
@pytest.mark.parametrize("fmt", ["pdf", "docx"])
def test_rule_1_raw_and_images_take_no_expected_value(layer: str, fmt: str) -> None:
    valid = request(fmt=fmt)
    extra = m.ExpectedValue(text="Anlage", layers=(m.Layer(layer),), page=None)
    with pytest.raises(ValueError, match=f"{layer} takes no expected value"):
        dataclasses.replace(valid, expected=(*valid.expected, extra))


@pytest.mark.parametrize("layer", [A, B, C, PIXEL])
@pytest.mark.parametrize("page", [1, 2])
def test_rule_2_each_page_layer_needs_a_value_on_each_page(layer: str, page: int) -> None:
    def without(item: Any) -> Any:
        left = tuple(x for x in item.layers if not (x == layer and item.page == page))
        return dataclasses.replace(item, layers=left)

    valid = request()
    with pytest.raises(ValueError, match=f"{layer} page {page}"):
        request(expected=tuple(without(item) for item in valid.expected))
    # One value per layer is as good as one value for all four.
    split = tuple(
        m.ExpectedValue(text="Anlage", layers=(one,), page=item.page) for item in valid.expected for one in item.layers
    )
    assert request(expected=split)


def test_rule_2_a_page_layer_takes_no_value_without_a_page() -> None:
    extra = m.ExpectedValue(text="Anlage", layers=(m.Layer.PIXEL,), page=None)
    with pytest.raises(ValueError, match="pixel"):
        request(expected=(*request().expected, extra))


def test_rule_3_a_text_free_page_needs_pixel_and_only_pixel() -> None:
    assert request(text_free_pages=(2,))
    with pytest.raises(ValueError, match="pixel page 2"):
        request(text_free_pages=(2,), expected=expected_for(1))


def test_rule_4_an_empty_page_needs_no_value() -> None:
    assert request(empty_pages=(2,)).expected == expected_for(1)


def test_rule_5_a_wordless_page_needs_no_value() -> None:
    assert request(wordless_pages=(2,)).expected == expected_for(1)


def test_rule_6_a_page_nothing_covers_makes_the_request_invalid() -> None:
    with pytest.raises(ValueError, match="page 2"):
        request(expected=expected_for(1))


@pytest.mark.parametrize("name", ["text_free_pages", "empty_pages", "wordless_pages"])
def test_a_value_where_no_layer_may_see_text_contradicts_the_list(name: str) -> None:
    valid = request(**{name: (2,)})
    extra = m.ExpectedValue(text="Anlage", layers=(m.Layer.TEXT_PDFIUM,), page=2)
    with pytest.raises(ValueError, match="text_pdfium page 2"):
        dataclasses.replace(valid, expected=(*valid.expected, extra))


@pytest.mark.parametrize(
    ("first", "second"),
    [("text_free_pages", "empty_pages"), ("empty_pages", "wordless_pages"), ("text_free_pages", "wordless_pages")],
)
def test_a_page_in_two_lists_is_refused(first: str, second: str) -> None:
    with pytest.raises(ValueError, match="two lists"):
        request(**{first: (2,), second: (2,)})


@pytest.mark.parametrize("pages", [(0,), (3,), (2, 2), (-1,)])
def test_a_page_list_stays_inside_the_file(pages: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="page"):
        request(empty_pages=pages)


@pytest.mark.parametrize(("fmt", "count"), [("pdf", 0), ("pdf", 301), ("pdf", -1), ("docx", 1), ("odt", 2)])
def test_page_count_fits_the_format(fmt: str, count: int) -> None:
    with pytest.raises(ValueError, match="page_count"):
        request(fmt=fmt, page_count=count)


def test_the_largest_file_is_still_a_request() -> None:
    assert request(page_count=300).page_count == 300


def test_an_occurrence_with_a_box_needs_its_page() -> None:
    assert m.Occurrence(page=1, rect=BOX)
    assert m.Occurrence(page=1, rect=None)
    assert m.Occurrence(page=None, rect=None)
    with pytest.raises(ValueError, match="page"):
        m.Occurrence(page=None, rect=BOX)


@pytest.mark.parametrize("side", ["accepted", "rejected"])
@pytest.mark.parametrize("page", [0, 3])
def test_an_occurrence_outside_the_file_is_refused(side: str, page: int) -> None:
    at = {side: (m.Occurrence(page=2, rect=BOX),)}
    assert request(values=(dataclasses.replace(value(), **at),))
    with pytest.raises(ValueError, match="page"):
        request(values=(dataclasses.replace(value(), **{side: (m.Occurrence(page=page, rect=BOX),)}),))


def test_a_place_cannot_be_redacted_and_left_standing_at_once() -> None:
    here = m.Occurrence(page=1, rect=BOX)
    with pytest.raises(ValueError, match="accepted and rejected"):
        value(accepted=(here,), rejected=(here,))


def test_the_same_rejected_box_does_not_count_twice() -> None:
    here = m.Occurrence(page=1, rect=BOX)
    with pytest.raises(ValueError, match="twice"):
        value(rejected=(here, here))
    # Without a box two occurrences are two places nobody can tell apart.
    loose = m.Occurrence(page=1, rect=None)
    assert value(rejected=(loose, loose))


@pytest.mark.parametrize("text", ["", " ", "\u00ad", "\u200b\n", "\x00"])
def test_a_text_nobody_can_search_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="searchable"):
        value(text)
    with pytest.raises(ValueError, match="searchable"):
        m.ExpectedValue(text=text, layers=(m.Layer.PIXEL,), page=1)


def test_value_ids_are_the_index_in_the_list() -> None:
    assert request(values=(value(), value(value_id=1)), source_words=2)
    with pytest.raises(ValueError, match="value_id"):
        request(values=(value(value_id=1),))


def test_the_request_counts_what_it_searches_and_what_there_was() -> None:
    small = request(source_words=65)
    assert (small.source_words, small.searched_words) == (65, 1)
    with pytest.raises(ValueError, match="source_words"):
        request(source_words=0)


@pytest.mark.parametrize("sha", ["", "0" * 63, "G" * 64, "A" * 64, "0" * 65])
def test_the_hash_of_the_file_is_a_sha256(sha: str) -> None:
    with pytest.raises(ValueError, match="sha256"):
        request(output_sha256=sha)


def test_an_expected_value_names_its_layers_once() -> None:
    for layers in ((), (m.Layer.PIXEL, m.Layer.PIXEL)):
        with pytest.raises(ValueError, match="layers"):
            m.ExpectedValue(text="Anlage", layers=layers, page=1)


def test_no_error_and_no_repr_shows_a_value() -> None:
    whole = request()
    assert SECRET not in repr(whole)
    assert "Anlage" not in repr(whole)
    with pytest.raises(ValueError, match="page") as caught:
        request(values=(value(rejected=(m.Occurrence(page=9, rect=None),)),))
    assert SECRET not in str(caught.value)
    with pytest.raises(ValueError, match="page 2") as caught:
        request(expected=expected_for(1))
    assert "Anlage" not in str(caught.value)


# --- the plan -----------------------------------------------------------------------------


@pytest.mark.parametrize(("fmt", "layers"), [("pdf", PDF_LAYERS), ("docx", OFFICE_LAYERS), ("odt", OFFICE_LAYERS)])
def test_full_coverage_names_every_layer_of_the_format(fmt: str, layers: tuple[str, ...]) -> None:
    full = plan(fmt=fmt)
    assert {planned.layer.value for planned in full.layers} == set(layers)
    assert full.complete


def test_full_coverage_reads_every_page_with_every_page_layer() -> None:
    full = plan(page_count=5, empty_pages=(3,), wordless_pages=(4,), text_free_pages=(5,))
    assert set(full.control_points()) == {(layer, page) for layer in (A, B, C, PIXEL) for page in range(1, 6)} | {
        (RAW, None),
        (IMAGES, None),
    }


def test_a_plan_without_a_layer_or_a_page_is_not_complete() -> None:
    full = plan()
    for layer in range(len(full.layers)):
        assert not dataclasses.replace(full, layers=full.layers[:layer] + full.layers[layer + 1 :]).complete
    short = tuple(dataclasses.replace(x, pages=x.pages[:1]) for x in full.layers)
    assert not dataclasses.replace(full, layers=short).complete


def test_a_plan_refuses_a_layer_of_another_format_and_a_layer_twice() -> None:
    full = plan()
    office = m.PlannedLayer(layer=m.Layer.OFFICE_TEXT, pages=())
    with pytest.raises(ValueError, match="office_text"):
        dataclasses.replace(full, layers=(*full.layers, office))
    with pytest.raises(ValueError, match="twice"):
        dataclasses.replace(full, layers=(*full.layers, full.layers[0]))


def test_require_control_refuses_a_plan_that_is_not_the_one_of_the_request() -> None:
    whole = request()
    m.require_control(whole, m.full_coverage(whole))
    for other in (
        dataclasses.replace(m.full_coverage(whole), layers=()),
        plan(page_count=1),
        plan(wordless_pages=(2,)),
        plan(fmt="docx"),
    ):
        with pytest.raises(ValueError, match="plan"):
            m.require_control(whole, other)


# --- the head of a layer ------------------------------------------------------------------


def text_fields(kind: Any, path: str = "") -> set[str]:
    """Every field of kind, however deep, that holds a free string."""
    found: set[str] = set()
    for name, hint in typing.get_type_hints(kind).items():
        todo = [hint]
        while todo:
            item = todo.pop()
            item = getattr(item, "__value__", item)
            if item is str:
                found.add(f"{path}{name}")
            elif dataclasses.is_dataclass(item):
                found |= text_fields(item, f"{path}{name}.")
            else:
                todo += typing.get_args(item)
    return found


def test_the_head_holds_no_free_text() -> None:
    assert text_fields(m.LayerHead) == {"tool_version", "loaded_modules"}
    # The same scan finds the text where it belongs.
    assert "pages.norm.text" in text_fields(m.LayerText)
    assert text_fields(m.JudgeAnswer) == {"findings.digest", "loaded_modules"}


def test_only_the_judge_speaks_about_notes_and_read_words() -> None:
    names = {kind: {f.name for f in dataclasses.fields(kind)} for kind in (m.LayerHead, m.CheckRequest, m.ImageRecord)}
    # The one counter of the request, searched words against all words, is no word of a page.
    names[m.CheckRequest].remove("source_words")
    for kind, fields in names.items():
        assert not [name for name in fields if "note" in name or name.endswith(("word", "words", "read"))], kind
    assert "outcomes" not in names[m.LayerHead]
    assert {"notes", "images"} <= {f.name for f in dataclasses.fields(m.JudgeAnswer)}


@pytest.mark.parametrize("version", ["159.0.8149.0", "pypdf 7.2.0", "4:26.8.3.1-0+deb13u1".replace(":", "-"), "x" * 64])
def test_a_tool_version_of_the_allowed_characters_passes(version: str) -> None:
    assert head(A, tool_version=version).tool_version == version


@pytest.mark.parametrize("version", ["", "x" * 65, "M\u00fcller", "a:b", "a/b", "a\nb", "a\n"])
def test_a_tool_version_with_other_characters_is_refused(version: str) -> None:
    with pytest.raises(ValueError, match="tool_version"):
        head(A, tool_version=version)


@pytest.mark.parametrize("layer", [A, B, C, PIXEL])
def test_a_layer_with_a_foreign_engine_names_its_version(layer: str) -> None:
    with pytest.raises(ValueError, match="tool_version"):
        head(layer, tool_version=None)


@pytest.mark.parametrize("modules", [("sys", "json"), ("json", "json"), ("M\u00fcller",), ("a.b",), ("a b",)])
def test_loaded_modules_are_sorted_plain_names(modules: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="loaded_modules"):
        head(A, loaded_modules=modules)


def test_a_compiled_module_with_a_number_in_front_is_a_plain_name() -> None:
    assert head(A, loaded_modules=("81d243bd2c585b0f4821__mypyc", "sys"))


@pytest.mark.parametrize(
    ("layer", "changes"),
    [
        (A, {"page_images": "pixel"}),
        (A, {"control": "raw"}),
        (A, {"control_image": True}),
        (A, {"revisions": 1}),
        (A, {"hits": "raw"}),
        (A, {"images": "image"}),
        (RAW, {"control": "image"}),
        (IMAGES, {"control": "raw"}),
        (PIXEL, {"control": "raw"}),
        (PIXEL, {"saw_text": "seen"}),
        (RAW, {"languages": "all"}),
    ],
)
def test_a_layer_answers_only_what_belongs_to_it(layer: str, changes: dict[str, Any]) -> None:
    parts = {
        "pixel": page_images((1,)),
        "raw": raw_control(raw_page(1)),
        "image": m.ImageControl(image_count=0, unmatched=0),
        "seen": seen(True, True),
        "all": tuple(m.OcrLanguage),
    }
    hit = m.RawHit(value_id=0, place=m.Place.METADATA, page=None, count=1, form=m.SearchForm.UTF8, part=None)
    special = {("hits", "raw"): (hit,), ("images", "image"): (image(),)}
    built = {
        key: special.get((key, word), parts.get(word, word)) if isinstance(word, str) else word
        for key, word in changes.items()
    }
    with pytest.raises(ValueError, match=next(iter(changes))):
        head(layer, **built)


@pytest.mark.parametrize(
    ("layer", "changes"),
    [
        (A, {"saw_text": ()}),
        (A, {"saw_text": "one"}),
        (OFFICE, {"saw_text": ()}),
        (PIXEL, {"page_images": ()}),
        (PIXEL, {"page_images": "one turn"}),
        (RAW, {"control": None}),
        (RAW, {"pages": (1,)}),
        (IMAGES, {"control": None}),
        (RAW, {"revisions": 1}),
    ],
)
def test_a_layer_that_says_ok_has_said_everything(layer: str, changes: dict[str, Any]) -> None:
    parts = {"one": seen(True), "one turn": page_images((1, 2))[:3]}
    built = {key: parts.get(word, word) if isinstance(word, str) else word for key, word in changes.items()}
    with pytest.raises(ValueError, match="|".join(changes)):
        head(layer, **built)


def test_an_old_revision_written_for_a_second_run_is_also_a_finding() -> None:
    assert head(RAW, revisions=2, structure=(structure("old_revision", count=2),)).revisions == 2


@pytest.mark.parametrize(
    ("word", "reason"), [("unverifiable", None), ("orphan_content", "limit_reached"), ("encrypted", "glyph_gap")]
)
def test_the_reason_stands_at_unverifiable_and_only_there(word: str, reason: str | None) -> None:
    with pytest.raises(ValueError, match="reason"):
        structure(word, reason)
    with pytest.raises(ValueError, match="reason"):
        finding(
            kind=m.FindingKind.STRUCTURE,
            value_id=None,
            match=None,
            score=None,
            place=None,
            digest=None,
            structure=m.StructureWord(word),
            reason=None if reason is None else m.UnreadableReason(reason),
        )


def test_an_unknown_reason_is_refused() -> None:
    known = structure("unverifiable", "glyph_gap")
    with pytest.raises(ValueError, match="reason"):
        dataclasses.replace(known, reason="because")
    with pytest.raises(ValueError, match="known word"):
        m.from_answer(m.StructureCount, {"word": "unverifiable", "reason": "because", "page": None, "count": 1})


@pytest.mark.parametrize("count", [0, -1, True, 1.0])
def test_a_structure_count_is_a_whole_number_from_one(count: Any) -> None:
    with pytest.raises(ValueError, match="count"):
        m.StructureCount(word=m.StructureWord.ENCRYPTED, reason=None, page=None, count=count)


def test_a_raw_hit_has_no_box_and_therefore_no_visible_picture() -> None:
    given = {"value_id": 0, "page": 1, "count": 1, "form": m.SearchForm.DRAWN, "part": None}
    assert m.RawHit(place=m.Place.IMAGE_HIDDEN, **given)
    with pytest.raises(ValueError, match="image_pixels"):
        m.RawHit(place=m.Place.IMAGE_PIXELS, **given)


# --- the raw layer ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "flags", "met"),
    [
        ("text", {}, True),
        ("image", {"glyphs": False, "image": True}, True),
        ("form", {"glyphs": False}, True),
        ("drawing", {"glyphs": False, "drawing": True}, True),
        ("blank", {"glyphs": False}, False),
        ("unread", {"glyphs": False}, False),
    ],
)
def test_the_raw_control_per_kind_of_page(kind: str, flags: dict[str, bool], met: bool) -> None:
    """Every painting page passes, a blank one only as a confirmed empty page, an unread one never."""
    full = plan()
    raw = head(RAW, control=raw_control(raw_page(1), raw_page(2, kind, **flags)))
    assert m.structure_met(answers(full, None, raw=raw).heads, full) is met


def empty_heads(**changes: Any) -> tuple[Any, tuple[Any, ...]]:
    """A file whose second page is claimed empty, and every layer agrees unless changed."""
    full = plan(empty_pages=(2,))
    healthy = {layer: head(layer, saw_text=seen(True, False)) for layer in (A, B, C)}
    healthy[RAW] = head(RAW, control=raw_control(raw_page(1), raw_page(2, "blank", glyphs=False)))
    healthy[PIXEL] = head(PIXEL, page_images=page_images((1, 2), uniform=(2,)))
    return full, answers(full, None, **(healthy | changes)).heads


def test_a_blank_page_passes_the_raw_control_once_it_is_confirmed_empty() -> None:
    full, heads = empty_heads()
    assert m.empty_state(2, heads) == "confirmed"
    assert m.structure_met(heads, full)


def test_a_blank_page_that_shows_something_does_not_pass_the_raw_control() -> None:
    full, heads = empty_heads(pixel=head(PIXEL))
    assert m.empty_state(2, heads) == "blind"
    assert not m.structure_met(heads, full)


@pytest.mark.parametrize("seen_as", ["image", "drawing"])
def test_a_scanned_empty_page_is_a_note_and_no_stop(seen_as: str) -> None:
    raw = head(RAW, control=raw_control(raw_page(1), raw_page(2, seen_as, glyphs=False, **{seen_as: True})))
    _, heads = empty_heads(raw=raw, pixel=head(PIXEL))
    assert m.empty_state(2, heads) == "without_words"


@pytest.mark.parametrize("seen_as", ["image", "drawing"])
def test_a_drawn_page_the_renderer_shows_as_blank_is_blind(seen_as: str) -> None:
    """Rule 5 asks for a page image that is not one colour; one that is shows nothing of the picture."""
    raw = head(RAW, control=raw_control(raw_page(1), raw_page(2, seen_as, glyphs=False, **{seen_as: True})))
    assert m.empty_state(2, empty_heads(raw=raw)[1]) == "blind"


def test_a_scanned_empty_page_needs_the_control_image() -> None:
    raw = head(RAW, control=raw_control(raw_page(1), raw_page(2, "image", glyphs=False, image=True)))
    _, heads = empty_heads(raw=raw, pixel=head(PIXEL, control_image=False))
    assert m.empty_state(2, heads) == "blind"


def _contradictions() -> dict[str, Any]:
    """One layer at a time that sees a character on page 2, or does not speak about it."""
    glyphs = raw_control(raw_page(1), raw_page(2))
    unread = raw_control(raw_page(1), raw_page(2, "unread", glyphs=False))
    return {
        "text in A": {A: head(A)},
        "text in B": {B: head(B)},
        "text in C": {C: head(C)},
        "glyphs in raw": {RAW: head(RAW, control=glyphs)},
        "raw did not read the page": {RAW: head(RAW, control=unread)},
        "raw has no such page": {RAW: head(RAW, pages=(1,), control=raw_control(raw_page(1)))},
        "A is missing": {A: None},
        "B is missing": {B: None},
        "C is missing": {C: None},
        "raw is missing": {RAW: None},
        "pixel is missing": {PIXEL: None},
        "A did not finish": {A: head(A, ok=False, saw_text=seen(True, False))},
    }


CONTRADICTIONS = (
    "text in A",
    "text in B",
    "text in C",
    "glyphs in raw",
    "raw did not read the page",
    "raw has no such page",
    "A is missing",
    "B is missing",
    "C is missing",
    "raw is missing",
    "pixel is missing",
    "A did not finish",
)


@pytest.mark.parametrize("case", CONTRADICTIONS)
def test_an_empty_page_someone_contradicts_is_blind(case: str) -> None:
    assert set(_contradictions()) == set(CONTRADICTIONS)
    assert m.empty_state(2, empty_heads(**_contradictions()[case])[1]) == "blind"


def test_a_page_image_that_is_not_one_colour_without_anything_drawn_is_blind() -> None:
    assert m.empty_state(2, empty_heads(pixel=head(PIXEL))[1]) == "blind"


def test_one_turn_that_is_not_one_colour_is_enough_to_contradict() -> None:
    images = page_images((1, 2), uniform=(2,))
    mixed = (*images[:3], dataclasses.replace(images[3], uniform=False))
    assert m.empty_state(2, empty_heads(pixel=head(PIXEL, page_images=mixed))[1]) == "blind"


@pytest.mark.parametrize(
    ("kind", "flags"),
    [
        ("blank", {"glyphs": True}),
        ("blank", {"glyphs": False, "image": True}),
        ("blank", {"glyphs": False, "drawing": True}),
        ("image", {"glyphs": False}),
        ("drawing", {"glyphs": False}),
    ],
)
def test_the_kind_of_a_page_and_what_lies_on_it_agree(kind: str, flags: dict[str, bool]) -> None:
    with pytest.raises(ValueError, match="kind"):
        raw_page(1, kind, **flags)


@pytest.mark.parametrize("pages", [(1, 1), (2,), (1, 3)])
def test_the_raw_control_counts_its_pages_through(pages: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="pages"):
        raw_control(*(raw_page(page) for page in pages))


@pytest.mark.parametrize(
    ("fmt", "control", "met"),
    [
        ("pdf", {"pages": 2}, True),
        ("pdf", {"pages": 1}, False),
        ("pdf", {"pages": 3}, False),
        ("pdf", {"pages": 2, "damaged": 1}, False),
        ("docx", {"main_part": True}, True),
        ("docx", {"main_part": False}, False),
        ("odt", {"main_part": True, "damaged": 1}, False),
    ],
)
def test_the_raw_control_per_file(fmt: str, control: dict[str, Any], met: bool) -> None:
    full = plan(fmt=fmt)
    count = control.pop("pages", 0)
    raw = head(RAW, count, control=raw_control(*(raw_page(n) for n in range(1, count + 1)), **control))
    assert m.structure_met((raw,), full) is met


# --- pictures -----------------------------------------------------------------------------


def test_a_picture_of_each_state_can_be_built() -> None:
    assert image()
    assert image(state="uniform")
    assert image(state="unverifiable")
    assert image(fmt=m.FileFormat.DOCX, draws=())


@pytest.mark.parametrize(
    ("changes", "match"),
    [
        ({"draws": ()}, "draws"),
        ({"placed": False}, "draws"),
        ({"fmt": m.FileFormat.ODT}, "draws"),
        ({"readings": ()}, "readings"),
        ({"state": "uniform", "readings": "one"}, "readings"),
        ({"state": "unverifiable", "readings": "one"}, "readings"),
        ({"state": "unverifiable", "reason": None}, "reason"),
        ({"reason": "image_small"}, "reason"),
        ({"state": "uniform", "reason": "image_small"}, "reason"),
        ({"view": "preview"}, "preview"),
        ({"readings": "twice"}, "readings"),
        ({"width": 0}, "width"),
    ],
)
def test_a_picture_that_contradicts_itself_is_refused(changes: dict[str, Any], match: str) -> None:
    parts = {"one": (reading(),), "twice": (reading(), reading())}
    if isinstance(changes.get("readings"), str):
        changes = changes | {"readings": parts[changes["readings"]]}
    if changes.get("reason"):
        changes = changes | {"reason": m.UnreadableReason(changes["reason"])}
    with pytest.raises(ValueError, match=match):
        image(**changes)


@pytest.mark.parametrize("changes", [{"turn": 180}, {"turn": 45}, {"scale": 0}, {"scale": -1}, {"border": -1}])
def test_a_reading_outside_its_range_is_refused(changes: dict[str, int]) -> None:
    assert reading(turn=90, scale=3, border=12)
    with pytest.raises(ValueError, match=next(iter(changes))):
        reading(**changes)


@pytest.mark.parametrize("name", ["turn", "scale", "border"])
def test_a_reading_has_to_name_all_three_measures(name: str) -> None:
    given = {"number": 1, "turn": 0, "scale": 1, "border": 0}
    del given[name]
    with pytest.raises(TypeError, match=name):
        m.ImageReading(**given)
    with pytest.raises(ValueError, match="fields"):
        m.from_answer(m.ImageReading, given)


def test_a_matrix_is_six_finite_numbers() -> None:
    for matrix in (MATRIX[:5], (*MATRIX, 1.0), (*MATRIX[:5], float("nan")), (*MATRIX[:5], float("inf"))):
        with pytest.raises(ValueError, match="matrix"):
            dataclasses.replace(m.ImageDraw(page=1, matrix=MATRIX), matrix=matrix)


def test_a_control_image_nobody_read_is_an_answer_only_of_a_layer_that_has_one() -> None:
    assert head(PIXEL, control_image=False)
    with pytest.raises(ValueError, match="control_image"):
        head(A, control_image=False)


def test_a_page_image_names_a_known_turn_and_rotation() -> None:
    first = page_images((1,))[0]
    for changes in ({"turn": 270}, {"rotation": 45}, {"crop": (0.0, 0.0, 0.0, 842.0)}, {"width": 0}):
        with pytest.raises(ValueError, match=next(iter(changes))):
            dataclasses.replace(first, **changes)


def test_two_views_share_a_number_and_two_pictures_do_not() -> None:
    assert image_head(image(1), image(1, "mask", readings=(reading(11),)))
    with pytest.raises(ValueError, match="images"):
        image_head(image(1), image(1, readings=(reading(11),)))


def test_a_reading_number_names_one_file() -> None:
    with pytest.raises(ValueError, match="readings"):
        image_head(image(1), image(2, readings=(reading(10),)))


def test_the_head_counts_every_picture() -> None:
    with pytest.raises(ValueError, match="image_count"):
        image_head(image(1), control=m.ImageControl(image_count=2, unmatched=0))


def test_an_unreadable_picture_is_a_structure_finding_of_the_same_head() -> None:
    record = image(state="unverifiable")
    assert image_head(record, structure=(structure("unverifiable", "image_format", 1),))
    for wrong in ((), (structure("unverifiable", "image_small"),), (structure("orphan_content"),)):
        with pytest.raises(ValueError, match="unverifiable"):
            image_head(record, structure=wrong)


# --- text of a layer ----------------------------------------------------------------------


def piece(place: str = "page_text", page: int | None = 1, text: str = "Max", boxes: Any = ()) -> Any:
    return m.TextPiece(place=m.Place(place), page=page, norm=normalize(text), boxes=boxes)


def test_the_text_of_a_layer_is_kept_out_of_its_repr() -> None:
    whole = m.LayerText(layer=m.Layer.TEXT_PDFIUM, pages=(piece(text=SECRET),), pieces=(piece("metadata", None),))
    assert SECRET not in repr(whole)


def test_boxes_cover_every_raw_character_or_none() -> None:
    assert piece(boxes=(BOX, None, BOX))
    assert piece(text="Mu\u0308", boxes=(BOX, BOX, BOX))
    with pytest.raises(ValueError, match="boxes"):
        piece(boxes=(BOX, BOX))


def test_text_in_visible_pixels_has_a_page_and_boxes() -> None:
    assert piece("image_pixels", 1, boxes=(BOX,) * 3)
    assert piece("image_hidden", None)
    for page, boxes in ((None, (BOX,) * 3), (1, ()), (1, (BOX, None, BOX))):
        with pytest.raises(ValueError, match="image_pixels"):
            piece("image_pixels", page, boxes=boxes)


def test_page_text_stands_once_per_page_and_in_a_visible_place() -> None:
    for pages in ((piece(), piece()), (piece(page=None),), (piece("metadata"),)):
        with pytest.raises(ValueError, match="pages"):
            m.LayerText(layer=m.Layer.TEXT_PDFIUM, pages=pages, pieces=())


# --- findings -----------------------------------------------------------------------------


def test_a_finding_has_no_field_for_the_value() -> None:
    names = {f.name for f in dataclasses.fields(m.Finding)}
    assert not {"text", "value", "needle", "raw"} & names
    assert text_fields(m.Finding) == {"digest"}


def test_the_digest_is_marked_and_stays_out_of_every_log() -> None:
    marked = {f.name for f in dataclasses.fields(m.Finding) if f.metadata.get("runtime_only")}
    assert marked == {"digest"}
    found = finding()
    assert found.to_log() == {"layer": A, "page": 1, "place": "page_text", "value_id": 0}
    for shown in (repr(found), str(found), json.dumps(found.to_log())):
        assert found.digest not in shown
        assert SECRET not in shown


def test_the_digest_is_the_start_of_sha256() -> None:
    # printf abc | sha256sum
    assert m.digest("abc") == "ba7816bf8f01cfea"
    # A document can hold half a character; the checker must not stop over it.
    assert len(m.digest("\ud800")) == 16


def test_a_visible_hit_in_pixels_needs_page_and_box() -> None:
    pixels = m.Place.IMAGE_PIXELS
    assert finding(place=pixels, page=1, rect=BOX)
    assert finding(place=m.Place.IMAGE_HIDDEN, page=None, rect=None)
    for page, rect in ((None, None), (1, None)):
        with pytest.raises(ValueError, match="image_pixels"):
            finding(place=pixels, page=page, rect=rect)


def test_a_hit_without_a_place_is_still_a_finding() -> None:
    assert finding(place=None).place is None


@pytest.mark.parametrize(
    "changes",
    [
        {"value_id": None},
        {"value_id": -1},
        {"match": None},
        {"score": None},
        {"score": 101.0},
        {"score": float("nan")},
        {"digest": None},
        {"digest": SECRET},
        {"structure": "encrypted"},
        {"rect": BOX, "page": None},
        {"rect": (60.0, 20.0, 10.0, 32.0)},
        {"page": 0},
        {"count": 0},
    ],
    ids=lambda changes: "-".join(changes),
)
def test_a_value_finding_that_is_not_whole_is_refused(changes: dict[str, Any]) -> None:
    if "structure" in changes:
        changes = {"structure": m.StructureWord.ENCRYPTED}
    with pytest.raises(ValueError, match=next(iter(changes))):
        finding(**changes)


@pytest.mark.parametrize("name", ["value_id", "match", "score", "place", "digest"])
def test_a_structure_finding_carries_nothing_of_a_value(name: str) -> None:
    clean = structure_finding("orphan_content", page=2)
    assert (clean.kind, clean.page, clean.value_id, clean.count) == ("structure", 2, None, 1)
    with pytest.raises(ValueError, match=name):
        dataclasses.replace(clean, **{name: getattr(finding(), name)})
    with pytest.raises(ValueError, match="structure"):
        dataclasses.replace(clean, structure=None)


def test_a_count_of_the_head_arrives_in_the_finding() -> None:
    found = structure("unverifiable", "glyph_gap", 3, 94).to_finding(m.Layer.RAW)
    assert (found.layer, found.structure, found.reason, found.page, found.count) == (
        RAW,
        "unverifiable",
        "glyph_gap",
        3,
        94,
    )


# --- the judge ----------------------------------------------------------------------------


def test_a_page_note_names_its_page() -> None:
    assert note("image_without_words", None)
    with pytest.raises(ValueError, match="page"):
        note("page_without_words", None)


def test_the_judge_never_leaves_a_picture_to_read() -> None:
    with pytest.raises(ValueError, match="known word"):
        m.from_answer(m.ImageOutcome, {"number": 1, "view": "whole", "word": "to_read"})


def test_one_picture_has_one_state_and_one_page_one_note() -> None:
    full = plan(wordless_pages=(2,))
    twice = (outcome(1, "read"), outcome(1, "no_words"))
    with pytest.raises(ValueError, match="images"):
        judge(full, images=twice)
    with pytest.raises(ValueError, match="notes"):
        judge(full, notes=(note("page_without_words", 2),) * 2)
    # Three photos on one page are three notes, the report adds them up.
    assert judge(full, notes=(note("image_without_words", 1),) * 3)
    with pytest.raises(ValueError, match="controls"):
        judge(full, controls=(m.Control(layer=m.Layer.RAW, page=None, met=True),) * 2)


def checked(judged: Any, full: Any, **heads: Any) -> None:
    m.require_judge(judged, answers(full, judged, **heads).heads, full)


def test_a_state_without_its_picture_and_a_picture_without_its_state_are_refused() -> None:
    full = plan()
    heads = {IMAGES: image_head(image(1))}
    checked(judge(full, images=(outcome(1, "read"),)), full, **heads)
    for images in ((), (outcome(2, "read"),), (outcome(1, "read"), outcome(2, "read")), (outcome(1, "read", "mask"),)):
        with pytest.raises(ValueError, match="images"):
            checked(judge(full, images=images), full, **heads)


@pytest.mark.parametrize(
    ("state", "word", "fits"),
    [
        ("uniform", "uniform", True),
        ("uniform", "read", False),
        ("unverifiable", "unverifiable", True),
        ("unverifiable", "read", False),
        ("to_read", "uniform", False),
        ("to_read", "unverifiable", False),
    ],
)
def test_the_state_before_the_reading_binds_the_judge(state: str, word: str, fits: bool) -> None:
    full = plan()
    found = (structure("unverifiable", "image_format"),) if state == "unverifiable" else ()
    heads = {IMAGES: image_head(image(state=state), structure=found)}
    judged = judge(full, images=(outcome(1, word),))
    if fits:
        checked(judged, full, **heads)
    else:
        with pytest.raises(ValueError, match="images"):
            checked(judged, full, **heads)


def test_a_judge_that_skips_a_control_is_refused() -> None:
    full = plan()
    whole = judge(full)
    for at in range(len(whole.controls)):
        left = whole.controls[:at] + whole.controls[at + 1 :]
        with pytest.raises(ValueError, match="controls"):
            checked(dataclasses.replace(whole, controls=left), full)


def test_the_page_of_an_unmet_raw_control_may_be_named_as_well() -> None:
    full = plan()
    whole = judge(full, unmet=((RAW, None),))
    page = m.Control(layer=m.Layer.RAW, page=2, met=False)
    checked(dataclasses.replace(whole, controls=(*whole.controls, page)), full)


@pytest.mark.parametrize("name", ["findings", "controls", "notes"])
def test_a_judge_that_leaves_the_plan_is_refused(name: str) -> None:
    full = plan()
    whole = judge(full)
    outside = {
        "findings": (finding(page=3),),
        "controls": (*whole.controls, m.Control(layer=m.Layer.OFFICE_TEXT, page=None, met=True)),
        "notes": (note("image_without_words", 3),),
    }[name]
    with pytest.raises(ValueError, match=name):
        checked(dataclasses.replace(whole, **{name: outside}), full)


# --- the verdict --------------------------------------------------------------------------


def photo_case(**changes: Any) -> tuple[Any, Any, tuple[Any, ...]]:
    """A PDF with one photo without words on page 1."""
    full = plan()
    given = {"images": (outcome(1, "no_words"),), "notes": (note("image_without_words", 1),)} | changes
    judged = judge(full, **given)
    return full, answers(full, judged, embedded_images=image_head(image(1))), judged.findings


def verdict_cases() -> dict[str, tuple[Any, Any, tuple[Any, ...]]]:
    """Name of the case, then plan, answers and findings."""
    full = plan()
    orphan = structure_finding("orphan_content", page=1)
    attachment = structure_finding("attachment_present")
    empty = plan(empty_pages=(2,))
    empty_unmet = (*((layer, 2) for layer in (A, B, C, PIXEL)), (RAW, None))
    return {
        "all good": (full, answers(full, judge(full)), ()),
        "a layer is not ok": (full, answers(full, judge(full), text_pdfminer=head(B, ok=False)), ()),
        "a layer is missing": (full, answers(full, judge(full), pixel=None), ()),
        "a layer without its control on one page": (full, answers(full, judge(full, unmet=((C, 2),))), ()),
        "a value": (full, answers(full, judge(full, findings=(finding(),))), (finding(),)),
        "a value only the judge knows": (full, answers(full, judge(full, findings=(finding(),))), ()),
        "a value only the caller knows": (full, answers(full, judge(full)), (finding(),)),
        "only a structure finding": (full, answers(full, judge(full)), (structure_finding("encrypted"),)),
        "only an attachment": (full, answers(full, judge(full)), (attachment,)),
        "only content without a page": (full, answers(full, judge(full)), (orphan,)),
        "a structure finding only the head knows": (
            full,
            answers(full, judge(full), pixel=head(PIXEL, structure=(structure("orphan_content", page=1),))),
            (),
        ),
        "a finding and a missing control": (full, answers(full, judge(full, unmet=((A, 1),))), (finding(),)),
        "a finding and a failed layer": (full, answers(full, judge(full), raw=None), (finding(),)),
        "an empty page nobody confirmed": (
            empty,
            answers(empty, judge(empty, unmet=empty_unmet)),
            (),
        ),
        "an empty plan": (
            dataclasses.replace(full, layers=()),
            m.Answers(heads=(), judge=judge(dataclasses.replace(full, layers=()))),
            (),
        ),
        "a plan without the raw layer": (
            dataclasses.replace(full, layers=full.layers[:3] + full.layers[4:]),
            answers(full, judge(full), raw=None),
            (),
        ),
        "no judge": (full, answers(full, None), ()),
        "a judge without a module list": (full, answers(full, judge(full, loaded_modules=())), ()),
        "a head without a module list": (full, answers(full, judge(full), raw=head(RAW, loaded_modules=())), ()),
        "a head too many": (full, m.Answers(heads=(*answers(full, None).heads, head(A)), judge=judge(full)), ()),
        "a layer that read one page less": (full, answers(full, judge(full), text_pypdf=head(A, 1)), ()),
        "a language nobody confirmed": (
            full,
            answers(full, judge(full), pixel=head(PIXEL, languages=tuple(m.OcrLanguage)[:2])),
            (),
        ),
        "a control image nobody spoke about": (
            full,
            answers(full, judge(full), embedded_images=head(IMAGES, control_image=None)),
            (),
        ),
        "a control image nobody could read": (
            full,
            answers(full, judge(full, unmet=((PIXEL, 1), (PIXEL, 2))), pixel=head(PIXEL, control_image=False)),
            (),
        ),
    }


VERDICTS = {
    "all good": "clean",
    "a layer is not ok": "failed",
    "a layer is missing": "failed",
    "a layer without its control on one page": "blind",
    "a value": "leak",
    "a value only the judge knows": "leak",
    "a value only the caller knows": "leak",
    "only a structure finding": "leak",
    "only an attachment": "leak",
    "only content without a page": "leak",
    "a structure finding only the head knows": "leak",
    "a finding and a missing control": "leak",
    "a finding and a failed layer": "failed",
    "an empty page nobody confirmed": "blind",
    "an empty plan": "failed",
    "a plan without the raw layer": "failed",
    "no judge": "failed",
    "a judge without a module list": "failed",
    "a head without a module list": "failed",
    "a head too many": "failed",
    "a layer that read one page less": "failed",
    "a language nobody confirmed": "failed",
    "a control image nobody spoke about": "failed",
    "a control image nobody could read": "blind",
}


@pytest.mark.parametrize("case", VERDICTS)
def test_verdict_table(case: str) -> None:
    full, given, findings = verdict_cases()[case]
    assert m.verdict_of(given, findings, full) == VERDICTS[case]


def test_exactly_one_line_of_the_table_is_clean() -> None:
    assert set(verdict_cases()) == set(VERDICTS)
    assert [case for case, word in VERDICTS.items() if word == "clean"] == ["all good"]


@pytest.mark.parametrize("fmt", ["docx", "odt"])
def test_an_office_file_can_be_clean_and_blind(fmt: str) -> None:
    full = plan(fmt=fmt)
    assert m.verdict_of(answers(full, judge(full)), (), full) == "clean"
    silent = head(OFFICE, 0, saw_text=(m.TextSeen(page=None, seen=False),))
    unmet = judge(full, unmet=((OFFICE, None),))
    assert m.verdict_of(answers(full, unmet, office_text=silent), (), full) == "blind"


@pytest.mark.parametrize("word", WORDS["StructureWord"])
@pytest.mark.parametrize("layer", PDF_LAYERS)
def test_every_structure_word_in_every_head_stops_the_output(word: str, layer: str) -> None:
    full = plan()
    reason = "limit_reached" if word == "unverifiable" else None
    loud = head(layer, structure=(structure(word, reason),))
    assert m.verdict_of(answers(full, judge(full), **{layer: loud}), (), full) == "leak"


@pytest.mark.parametrize("word", ["orphan_content", "attachment_present"])
def test_a_structure_finding_needs_no_value_to_stop_the_output(word: str) -> None:
    full = plan(values=(), source_words=0)
    found = (structure_finding(word),)
    assert m.verdict_of(answers(full, judge(full)), found, full) == "leak"


def broken_judges() -> dict[str, tuple[Any, Any]]:
    """Answers in which the judge says less than the heads force it to say."""
    full = plan()
    wordless = plan(wordless_pages=(2,))
    empty = plan(empty_pages=(2,))
    quiet = {layer: head(layer, saw_text=seen(True, False)) for layer in (A, B, C)}
    scan = {RAW: head(RAW, control=raw_control(raw_page(1), raw_page(2, "image", glyphs=False, image=True)))}
    hidden = {"view": "frame", "draws": (), "placed": False}
    hit = m.RawHit(value_id=0, place=m.Place.METADATA, page=None, count=1, form=m.SearchForm.UTF8, part=None)
    no_words = {"images": (outcome(1, "no_words"),)}
    frame = {"images": (outcome(1, "no_words", "frame"),)}
    return {
        "photo without its note": (full, answers(full, judge(full, **no_words), embedded_images=image_head(image(1)))),
        "wordless page without its note": (wordless, answers(wordless, judge(wordless, notes=()), **quiet, **scan)),
        "scanned empty page without its note": (empty, answers(empty, judge(empty), **quiet, **scan)),
        "hidden picture without image_unread": (
            full,
            answers(full, judge(full, **frame), embedded_images=image_head(image(1, **hidden))),
        ),
        "hidden raw hit without a finding": (full, answers(full, judge(full), raw=head(RAW, hits=(hit,)))),
        "a picture without a state": (full, answers(full, judge(full), embedded_images=image_head(image(1)))),
        "blank page called met": (
            full,
            answers(
                full,
                judge(full),
                raw=head(RAW, control=raw_control(raw_page(1), raw_page(2, "blank", glyphs=False))),
            ),
        ),
        "silent text layer called met": (full, answers(full, judge(full), text_pypdf=quiet[A])),
        "unmatched picture called met": (
            full,
            answers(
                full, judge(full), embedded_images=head(IMAGES, control=m.ImageControl(image_count=0, unmatched=1))
            ),
        ),
        "unread control image called met": (full, answers(full, judge(full), pixel=head(PIXEL, control_image=False))),
        "damaged stream called met": (
            full,
            answers(full, judge(full), raw=head(RAW, control=raw_control(raw_page(1), raw_page(2), damaged=1))),
        ),
        "text on an empty page called met": (empty, answers(empty, judge(empty))),
    }


BROKEN = (
    "photo without its note",
    "wordless page without its note",
    "scanned empty page without its note",
    "hidden picture without image_unread",
    "hidden raw hit without a finding",
    "a picture without a state",
    "blank page called met",
    "silent text layer called met",
    "unmatched picture called met",
    "unread control image called met",
    "damaged stream called met",
    "text on an empty page called met",
)


@pytest.mark.parametrize("case", BROKEN)
def test_a_judge_that_says_less_than_the_heads_never_ends_clean(case: str) -> None:
    assert set(broken_judges()) == set(BROKEN)
    full, given = broken_judges()[case]
    assert given.judge is not None
    with pytest.raises(ValueError, match="judge"):
        m.require_judge(given.judge, given.heads, full)
    assert m.verdict_of(given, (), full) == "failed"


def test_a_photo_without_words_is_clean_with_its_note() -> None:
    full, given, findings = photo_case()
    assert m.verdict_of(given, findings, full) == "clean"
    assert given.judge.notes == (note("image_without_words", 1),)


def test_a_photo_on_two_pages_needs_a_note_on_each() -> None:
    full = plan()
    draws = tuple(m.ImageDraw(page=page, matrix=MATRIX) for page in (1, 2))
    mask = image(1, "mask", readings=(reading(11),), draws=draws)
    images = image_head(image(1, draws=draws), mask)
    states = (outcome(1, "no_words"), outcome(1, "no_words", "mask"))
    both = (note("image_without_words", 1), note("image_without_words", 2))
    for notes, word in ((both, "clean"), (both[:1], "failed"), ((both[0], both[0]), "failed")):
        judged = judge(full, images=states, notes=notes)
        assert m.verdict_of(answers(full, judged, embedded_images=images), (), full) == word


def test_two_photos_on_one_page_need_two_notes() -> None:
    full = plan()
    images = image_head(image(1), image(2))
    states = (outcome(1, "no_words"), outcome(2, "no_words"))
    one = note("image_without_words", 1)
    for notes, word in (((one, one), "clean"), ((one,), "failed")):
        judged = judge(full, images=states, notes=notes)
        assert m.verdict_of(answers(full, judged, embedded_images=images), (), full) == word


def test_a_photo_in_an_office_file_has_a_note_without_a_page() -> None:
    full = plan(fmt="docx")
    images = image_head(image(1, fmt=m.FileFormat.DOCX, draws=()))
    state = (outcome(1, "no_words"),)
    for notes, word in (((note("image_without_words", None),), "clean"), ((), "failed")):
        judged = judge(full, images=state, notes=notes)
        assert m.verdict_of(answers(full, judged, embedded_images=images), (), full) == word


def test_a_hidden_picture_without_words_is_a_leak_with_its_reason() -> None:
    full = plan()
    images = image_head(image(1, "preview", draws=(), placed=False))
    found = structure_finding("unverifiable", "image_unread", IMAGES)
    judged = judge(full, images=(outcome(1, "no_words", "preview"),), findings=(found,))
    assert m.verdict_of(answers(full, judged, embedded_images=images), judged.findings, full) == "leak"


def listed_case(name: str, **changes: Any) -> tuple[Any, tuple[Any, ...]]:
    """A file whose second page is a scan without text, claimed by one of the lists."""
    full = plan(**{name: (2,)})
    heads = {layer: head(layer, saw_text=seen(True, False)) for layer in (A, B, C)}
    heads[RAW] = head(RAW, control=raw_control(raw_page(1), raw_page(2, "image", glyphs=False, image=True)))
    return full, answers(full, None, **(heads | changes)).heads


@pytest.mark.parametrize("name", ["text_free_pages", "wordless_pages", "empty_pages"])
def test_a_scan_nobody_contradicts_is_clean_in_every_list(name: str) -> None:
    full, heads = listed_case(name)
    notes = () if name == "text_free_pages" else (note("page_without_words", 2),)
    assert m.refuted_points(heads, full) == frozenset()
    assert m.verdict_of(m.Answers(heads=heads, judge=judge(full, notes=notes)), (), full) == "clean"


@pytest.mark.parametrize("name", ["text_free_pages", "wordless_pages", "empty_pages"])
@pytest.mark.parametrize("layer", [A, B, C, RAW])
def test_a_character_on_a_listed_page_is_blind(name: str, layer: str) -> None:
    """The list only claims that nobody can read there; a layer that does read refutes it."""
    full, heads = listed_case(name, **{layer: head(layer)})
    point = (layer, None if layer == RAW else 2)
    assert point in m.refuted_points(heads, full)
    unmet = tuple(m.refuted_points(heads, full))
    assert m.verdict_of(m.Answers(heads=heads, judge=judge(full, unmet=unmet)), (), full) == "blind"


def test_a_wordless_page_of_one_colour_is_blind() -> None:
    full, heads = listed_case("wordless_pages", pixel=head(PIXEL, page_images=page_images((1, 2), uniform=(2,))))
    assert m.refuted_points(heads, full) == {(PIXEL, 2)}


def test_a_page_of_one_colour_cannot_show_its_expected_word() -> None:
    full = plan()
    heads = answers(full, None, pixel=head(PIXEL, page_images=page_images((1, 2), uniform=(1,)))).heads
    assert m.refuted_points(heads, full) == {(PIXEL, 1)}


def test_nothing_but_verdict_of_makes_a_verdict() -> None:
    signature = inspect.signature(m.verdict_of)
    assert list(signature.parameters) == ["answers", "findings", "plan"]
    assert all(p.default is inspect.Parameter.empty for p in signature.parameters.values())
    makers = [
        name
        for name, item in vars(m).items()
        if inspect.isfunction(item) and typing.get_type_hints(item).get("return") is m.Verdict
    ]
    assert makers == ["verdict_of"]


def test_no_contract_has_a_default() -> None:
    """A default is a value nobody stated: it would turn a forgotten field into a harmless one."""
    kinds = [kind for kind in vars(m).values() if inspect.isclass(kind) and dataclasses.is_dataclass(kind)]
    assert len(kinds) > 20
    for kind in kinds:
        for item in dataclasses.fields(kind):
            assert item.default is dataclasses.MISSING, f"{kind.__name__}.{item.name}"
            assert item.default_factory is dataclasses.MISSING, f"{kind.__name__}.{item.name}"


# --- the result of a run ------------------------------------------------------------------


def runs(of_plan: Any) -> tuple[Any, ...]:
    return tuple(m.LayerRun(layer=planned.layer, tool_version="1.2.3") for planned in of_plan.layers)


def result(verdict: str, **changes: Any) -> Any:
    full = changes.pop("plan", None) or plan()
    judged = judge(full)
    given = {
        "plan": full,
        "verdict": m.Verdict(verdict),
        "findings": (),
        "controls": judged.controls,
        "notes": judged.notes,
        "layers": runs(full),
        "failures": (),
    }
    return m.CheckResult(**(given | changes))


@pytest.mark.parametrize("cause", WORDS["FailureCause"])
def test_every_cause_makes_the_result_failed(cause: str) -> None:
    layer = m.Layer.RAW if cause in LAYER_CAUSES else None
    failure = m.Failure(cause=m.FailureCause(cause), layer=layer)
    assert result("failed", failures=(failure,)).verdict == "failed"
    assert result("failed", failures=(failure,), findings=(finding(),), layers=(), controls=(), notes=())
    for other, findings in (("clean", ()), ("blind", ()), ("leak", (finding(),))):
        with pytest.raises(ValueError, match="fail"):
            result(other, findings=findings, failures=(failure,))


def test_the_causes_are_split_without_a_rest() -> None:
    assert set(LAYER_CAUSES) | set(FREE_CAUSES) == {cause.value for cause in m.FailureCause}


@pytest.mark.parametrize("cause", LAYER_CAUSES)
def test_a_cause_of_a_layer_names_it(cause: str) -> None:
    with pytest.raises(ValueError, match="layer"):
        m.Failure(cause=m.FailureCause(cause), layer=None)


@pytest.mark.parametrize("cause", FREE_CAUSES)
def test_a_cause_without_a_layer_invents_none(cause: str) -> None:
    with pytest.raises(ValueError, match="layer"):
        m.Failure(cause=m.FailureCause(cause), layer=m.Layer.RAW)


def test_failed_needs_a_cause() -> None:
    with pytest.raises(ValueError, match="fail"):
        result("failed")


def test_leak_needs_a_finding_and_blind_an_unmet_control() -> None:
    full = plan()
    unmet = judge(full, unmet=((A, 1),)).controls
    assert result("leak", findings=(finding(),))
    assert result("blind", controls=unmet)
    for changes in (
        {"verdict": "leak"},
        {"verdict": "blind"},
        {"verdict": "blind", "controls": unmet, "findings": (finding(),)},
    ):
        with pytest.raises(ValueError, match=changes["verdict"]):
            result(**changes)


def test_a_clean_result_is_a_whole_run_without_a_finding() -> None:
    full = plan()
    assert result("clean").verdict == "clean"
    unmet = judge(full, unmet=((PIXEL, 2),)).controls
    for changes in (
        {"findings": (finding(),)},
        {"findings": (structure_finding("attachment_present"),)},
        {"controls": unmet},
        {"controls": judge(full).controls[1:]},
        {"controls": ()},
        {"layers": runs(full)[1:]},
        {"layers": ()},
        {"plan": dataclasses.replace(full, layers=()), "layers": (), "controls": ()},
        {
            "plan": dataclasses.replace(full, layers=full.layers[:3]),
            "layers": runs(full)[:3],
            "controls": judge(dataclasses.replace(full, layers=full.layers[:3])).controls,
        },
    ):
        with pytest.raises(ValueError, match="clean"):
            result("clean", **changes)


@pytest.mark.parametrize("verdict", ["clean", "leak", "blind"])
def test_the_note_of_a_wordless_page_reaches_the_result(verdict: str) -> None:
    full = plan(wordless_pages=(1, 2))
    judged = judge(full, unmet=((RAW, None),) if verdict == "blind" else ())
    given = {"plan": full, "controls": judged.controls, "findings": (finding(),) if verdict == "leak" else ()}
    assert len(result(verdict, **given, notes=judged.notes).notes) == 2
    with pytest.raises(ValueError, match="note"):
        result(verdict, **given, notes=judged.notes[:1])


# --- the files between the processes ------------------------------------------------------


def samples() -> list[Any]:
    """One filled object per contract that travels as a file."""
    full = plan(wordless_pages=(2,))
    here, there = m.Occurrence(page=1, rect=BOX), m.Occurrence(page=2, rect=None)
    hit = m.RawHit(
        value_id=0,
        place=m.Place.OFFICE_PART,
        page=None,
        count=2,
        form=m.SearchForm.XML_ENTITY,
        part=m.OfficePart.COMMENT,
    )
    unread = structure("unverifiable", "image_jpx", 1)
    return [
        request(values=(value(accepted=(here,), rejected=(there,)),)),
        request(fmt="odt"),
        full,
        head(A),
        head(PIXEL),
        head(RAW, 0, hits=(hit,)),
        head(RAW, structure=(structure("old_revision"),), revisions=1),
        image_head(
            image(1),
            image(2, state="unverifiable", reason=m.UnreadableReason.IMAGE_JPX),
            structure=(unread,),
        ),
        m.LayerText(
            layer=m.Layer.TEXT_PDFIUM,
            pages=(piece(boxes=(BOX, None, BOX)),),
            pieces=(piece("metadata", None, "Mu\u0308ller"),),
        ),
        judge(full, findings=(finding(rect=BOX), structure_finding("unverifiable", "glyph_gap"))),
    ]


@pytest.mark.parametrize("index", range(10))
def test_a_contract_survives_its_file(index: int) -> None:
    whole = samples()[index]
    data = json.loads(json.dumps(m.to_answer(whole), allow_nan=False))
    again = m.from_answer(type(whole), data)
    assert again == whole
    assert type(again) is type(whole)


def forged(**changes: Any) -> Any:
    data = m.to_answer(head(RAW))
    data.update(changes)
    return data


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        "raw",
        forged(extra=1),
        {key: item for key, item in forged().items() if key != "loaded_modules"},
        {key: item for key, item in forged().items() if key != "structure"},
        forged(layer="rawer"),
        forged(ok=1),
        forged(ok="true"),
        forged(pages=[1, 2.0]),
        forged(pages=[1, True]),
        forged(pages={"1": 1}),
        forged(revisions=False),
        forged(structure=[{"word": "encrypted"}]),
        forged(control={"image_count": 0, "unmatched": 0}),
        forged(control={"image_count": 0}),
        forged(tool_version=5),
    ],
    ids=range(17),
)
def test_a_forged_answer_is_refused(data: Any) -> None:
    assert m.from_answer(m.LayerHead, forged())
    with pytest.raises(ValueError, match=r"."):
        m.from_answer(m.LayerHead, data)


@pytest.mark.parametrize("number", [float("nan"), float("inf"), 10**400, True, "1", None])
def test_only_finite_numbers_cross_the_border(number: Any) -> None:
    good = m.to_answer(m.ImageDraw(page=1, matrix=MATRIX))
    assert m.from_answer(m.ImageDraw, {"page": 1, "matrix": [1, 0, 0, 1, 0, 0]})
    with pytest.raises(ValueError, match="number"):
        m.from_answer(m.ImageDraw, good | {"matrix": [*good["matrix"][:5], number]})


def test_a_refusal_never_repeats_what_it_refused() -> None:
    for data in (forged(layer=SECRET), forged(**{SECRET: 1}), forged(tool_version=SECRET + "\u00fc")):
        with pytest.raises(ValueError, match=r".") as caught:
            m.from_answer(m.LayerHead, data)
        shown = str(caught.value)
        assert SECRET not in shown
        assert caught.value.__cause__ is None
        assert caught.value.__suppress_context__ or caught.value.__context__ is None


def test_a_wrong_type_is_refused_in_memory_as_well() -> None:
    with pytest.raises(ValueError, match="pages"):
        head(A, pages=[1, 2])
    with pytest.raises(ValueError, match="layer"):
        dataclasses.replace(head(A), layer=A)
    with pytest.raises(ValueError, match="norm"):
        dataclasses.replace(piece(), norm="Max")
    assert isinstance(piece().norm, NormalizedText)


# --- what a head has to say before the server believes it ----------------------------------


def test_a_healthy_head_of_every_layer_is_accepted() -> None:
    for fmt in ("pdf", "docx"):
        full = plan(fmt=fmt)
        for one in answers(full, None).heads:
            m.require_head(one, full)


@pytest.mark.parametrize(
    ("layer", "changes"),
    [
        (OFFICE, {}),
        (A, {"ok": False}),
        (A, {"loaded_modules": ()}),
        (A, {"structure": (3,)}),
        (PIXEL, {"control_image": None}),
        (PIXEL, {"languages": ()}),
        (IMAGES, {"languages": ("deu", "eng")}),
        (RAW, {"main_part": True}),
    ],
)
def test_a_head_that_cannot_carry_a_verdict_is_refused(layer: str, changes: dict[str, Any]) -> None:
    if "structure" in changes:
        changes = {"structure": (structure("annotation_present", page=3),)}
    if "languages" in changes:
        changes = {"languages": tuple(m.OcrLanguage(word) for word in changes["languages"])}
    built = head(RAW, 0) if "main_part" in changes else head(layer, **changes)
    with pytest.raises(ValueError, match=layer):
        m.require_head(built, plan())


def test_a_picture_of_another_format_is_refused() -> None:
    images = image_head(image(1, fmt=m.FileFormat.DOCX, draws=()))
    with pytest.raises(ValueError, match="embedded_images"):
        m.require_head(images, plan())
    outside = image_head(image(1, draws=(m.ImageDraw(page=3, matrix=MATRIX),)))
    with pytest.raises(ValueError, match="embedded_images"):
        m.require_head(outside, plan())


def test_a_raw_layer_that_saw_more_pages_is_blind_and_not_failed() -> None:
    full = plan()
    raw = head(RAW, 3)
    m.require_head(raw, full)
    judged = judge(full, unmet=((RAW, None),))
    assert m.verdict_of(answers(full, judged, raw=raw), (), full) == "blind"


# --- rules one at a time ------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad", [(10.0, 20.0, 60.0), (10.0, 32.0, 60.0, 20.0), (float("nan"), 0.0, 1.0, 1.0), (True, 0, 1, 1)]
)
def test_a_box_is_four_finite_numbers_the_right_way_round(bad: tuple[float, ...]) -> None:
    with pytest.raises(ValueError, match="rect"):
        dataclasses.replace(m.Occurrence(page=1, rect=BOX), rect=bad)


def test_every_page_number_starts_at_one() -> None:
    images = page_images((1,))
    records = (
        m.Occurrence(page=1, rect=None),
        m.ExpectedValue(text="Anlage", layers=(m.Layer.PIXEL,), page=1),
        seen(True)[0],
        images[0],
        structure("encrypted", page=1),
        m.RawHit(value_id=0, place=m.Place.XMP, page=1, count=1, form=m.SearchForm.HEX, part=None),
        raw_page(1),
        m.ImageDraw(page=1, matrix=MATRIX),
        piece(),
        finding(),
        note("image_without_words", 1),
        m.Control(layer=m.Layer.PIXEL, page=1, met=True),
    )
    for record in records:
        with pytest.raises(ValueError, match="page"):
            dataclasses.replace(record, page=0)


@pytest.mark.parametrize("pages", [(0, 1), (2, 1), (1, 1)])
def test_page_numbers_rise_from_one(pages: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="rising"):
        m.PlannedLayer(layer=m.Layer.PIXEL, pages=pages)
    with pytest.raises(ValueError, match="rising"):
        head(PIXEL, ok=False, pages=pages, page_images=())
    with pytest.raises(ValueError, match="rising"):
        request(empty_pages=pages)


def test_no_head_at_all_refutes_everything() -> None:
    for fmt in ("pdf", "docx"):
        full = plan(fmt=fmt)
        assert not m.structure_met((), full)
        assert m.refuted_points((), full) == set(full.control_points())


def test_a_missing_page_image_is_no_picture_without_words() -> None:
    raw = head(RAW, control=raw_control(raw_page(1), raw_page(2, "image", glyphs=False, image=True)))
    _, heads = empty_heads(raw=raw, pixel=head(PIXEL, 1))
    assert m.empty_state(2, heads) == "blind"


def test_an_unread_control_image_refutes_the_picture_layer() -> None:
    full = plan()
    heads = answers(full, None, embedded_images=head(IMAGES, control_image=False)).heads
    assert m.refuted_points(heads, full) == {(IMAGES, None)}


def test_a_silent_office_export_is_refuted() -> None:
    full = plan(fmt="odt")
    silent = head(OFFICE, 0, saw_text=(m.TextSeen(page=None, seen=False),))
    assert m.refuted_points(answers(full, None, office_text=silent).heads, full) == {(OFFICE, None)}


def test_null_is_refused_where_a_record_belongs() -> None:
    data = m.to_answer(head(A))
    for name in ("layer", "revisions", "loaded_modules"):
        with pytest.raises(ValueError, match=r"holds? "):
            m.from_answer(m.LayerHead, data | {name: None})
    with pytest.raises(ValueError, match="answer"):
        m.from_answer(m.Answers, {"heads": [None], "judge": None})


def test_a_confirmed_empty_page_does_not_stop_the_output() -> None:
    full, heads = empty_heads()
    assert m.refuted_points(heads, full) == frozenset()
    assert m.verdict_of(m.Answers(heads=heads, judge=judge(full)), (), full) == "clean"


def test_an_unconfirmed_empty_page_refutes_every_layer_on_it() -> None:
    full, heads = empty_heads(pixel=head(PIXEL))
    assert m.refuted_points(heads, full) == {(RAW, None), *((layer, 2) for layer in (A, B, C, PIXEL))}


def test_an_occurrence_of_a_pdf_may_lie_outside_of_every_page() -> None:
    loose = m.Occurrence(page=None, rect=None)
    assert request(values=(value(accepted=(loose,)),))


def test_an_expected_value_outside_the_file_is_refused() -> None:
    extra = m.ExpectedValue(text="Anlage", layers=(m.Layer.PIXEL,), page=3)
    with pytest.raises(ValueError, match="page 3 outside"):
        request(expected=(*request().expected, extra))


def test_a_plan_gives_pages_only_to_page_layers_and_only_real_ones() -> None:
    with pytest.raises(ValueError, match="raw"):
        m.PlannedLayer(layer=m.Layer.RAW, pages=(1,))
    full = plan()
    with pytest.raises(ValueError, match="outside"):
        dataclasses.replace(full, layers=(m.PlannedLayer(layer=m.Layer.PIXEL, pages=(1, 2, 3)),))


def test_a_layer_that_did_not_finish_may_know_nothing() -> None:
    broken = head(A, ok=False, pages=(), saw_text=(), tool_version=None, loaded_modules=())
    assert not broken.ok


@pytest.mark.parametrize(
    ("layer", "changes", "match"),
    [
        (A, {"saw_text": "page 1 twice"}, "saw_text"),
        (A, {"saw_text": "page 3"}, "saw_text"),
        (PIXEL, {"page_images": "page 1 twice"}, "page_images"),
        (PIXEL, {"page_images": "page 3"}, "page_images"),
        (PIXEL, {"languages": "deu twice"}, "languages"),
    ],
)
def test_no_head_contradicts_itself_even_unfinished(layer: str, changes: dict[str, Any], match: str) -> None:
    parts = {
        ("saw_text", "page 1 twice"): (*seen(True), *seen(False)),
        ("saw_text", "page 3"): seen(True, True, True),
        ("page_images", "page 1 twice"): (*page_images((1,)), *page_images((1,), uniform=(1,))),
        ("page_images", "page 3"): page_images((3,)),
        ("languages", "deu twice"): (m.OcrLanguage.DEU,) * 2,
    }
    built = {name: parts[name, word] for name, word in changes.items()}
    with pytest.raises(ValueError, match=match):
        head(layer, ok=False, **built)


def test_a_flat_page_and_a_control_of_two_formats_are_refused() -> None:
    with pytest.raises(ValueError, match="crop"):
        dataclasses.replace(page_images((1,))[0], crop=(0.0, 5.0, 595.0, 5.0))
    with pytest.raises(ValueError, match="main_part"):
        raw_control(raw_page(1), main_part=True)


def test_boxes_of_a_text_that_reads_as_nothing_are_fine() -> None:
    assert piece(text="\u00ad", boxes=(BOX,)).norm.text == ""


def test_a_head_that_read_other_pages_than_planned_is_refused() -> None:
    with pytest.raises(ValueError, match="other pages"):
        m.require_head(head(A, 1), plan())


def test_a_control_outside_the_file_is_refused() -> None:
    full = plan()
    whole = judge(full, unmet=((RAW, None),))
    outside = m.Control(layer=m.Layer.RAW, page=3, met=False)
    with pytest.raises(ValueError, match="outside the file"):
        checked(dataclasses.replace(whole, controls=(*whole.controls, outside)), full)
