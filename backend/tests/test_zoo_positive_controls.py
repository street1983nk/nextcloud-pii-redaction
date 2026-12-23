"""The two positive controls of the spike are judged a leak, a clean file is not (plan 04-13).

Success criterion 2 of this phase is one sentence: a measuring side that holds
the overlay file and the incrementally saved file for clean is worthless. The
spike measured both. An overlay left 84 of 88 secrets readable and an
incremental save left 81, and an exact comparison on the *unredacted* original
already missed 7 of 88 (spike 5.2, pitfall 9). So the cases here are not
examples, they are the measurement that decides whether ci/eval/e2_scan.py may
be believed at all.

Five verdicts and three rules over them:

    the overlay (P1)        the value stands under a black bar and both
                            extractors still read it: pdf_text_two.
    the incremental save    the value stands in the first revision only, and the
    (P2)                    verdict names that revision.
    the properties only     clean page text, the value in the document
                            properties: 16 of 88 secrets of the spike stood
                            there.
    the pixels only         the value is nothing but pixels of an embedded
                            image. Without tesseract this is a refusal and the
                            verdict is void, never clean; that tesseract really
                            reads it is a container case.
    the neutral file        no value anywhere: the one verdict that may say
                            clean.

    the duty before the row every row runs the positive control on the
                            unredacted original first. A failed control voids
                            the verdict instead of calling the file clean
                            (T-04-06).
    the counter control     with the exact comparison in place of the fuzzy
                            match at least one known case falls through, which
                            is what makes the fuzzy match of the harness a
                            measured need and not a preference.
    no value in the clear   a verdict names a channel, a place and a
                            fingerprint, never the value (T-04-04, T-04-08).

The values of these cases are the canary markers of ci/zoo/classes.json, so no
assert here carries one on its line: leaky_zoo_asserts() of
tests/test_zoo_class_proof.py holds that rule over this file as well. The files
of the five cases are the raw PDF and ZIP primitives of phase 3, not files of a
foreign tool: this module measures the *measuring side*, and the proof over the
zoo files that LibreOffice and the signing tool wrote runs in the container
(tests/test_container_zoo_build.py, CI proof in plan 04-18).
"""

import functools
import importlib.util
from collections.abc import Iterable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import CI_ROOT
from tests.test_zoo_class_proof import (
    BITMAP_WORD,
    XML_HEAD,
    builder,
    flate_object,
    glyph_pdf,
    image_pdf,
    incremental_pdf,
    leaky_zoo_asserts,
    overlay_pdf,
    plain_object,
    plain_pdf,
    proof,
    shown,
    two_revisions,
    wrapped,
    zipped,
)
from tests.zoo_markers import classes, fingerprint, marker

THIS_FILE: Final = Path(__file__)
# ci/ through the place sandbox.yml names and never through the repository root
# (see CI_ROOT in tests/conftest.py): in the image there is no repository root.
E2_SCAN: Final = CI_ROOT / "eval" / "e2_scan.py"
# A page without any value of the measurement on it.
PLAIN_LINE: Final = "Vermerk ohne Wert zur Akte 30-1-207/2026"
# An engine name no machine has, so the refusal of the pixel case is this test's and not the machine's.
ABSENT_ENGINE: Final = "tesseract-not-here-04-13"


@functools.cache
def e2() -> ModuleType:
    """ci/eval/e2_scan.py as a module, loaded inside the test and never at import (plan 02-12)."""
    spec = importlib.util.spec_from_file_location("ci_eval_e2_scan", E2_SCAN)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def channels_of(verdict: Any) -> list[str]:
    """The channels a verdict names, each once, sorted."""
    return sorted({finding.channel for finding in verdict.findings})


def places_of(verdict: Any, channel: str) -> list[str]:
    """Where one channel found something, sorted."""
    return sorted({finding.place for finding in verdict.findings if finding.channel == channel})


def prints_of(verdict: Any) -> list[str]:
    """The fingerprints a verdict names, each once, sorted."""
    return sorted({finding.fingerprint for finding in verdict.findings})


def plaintext_hits(haystack: str, values: Iterable[str]) -> int:
    """How often one of the values stands in the clear in a text; 0 is the gate and it is controlled."""
    return sum(haystack.count(value) for value in values if value)


# -- the files of the five cases ---------------------------------------------------------------


def properties_pdf(value: str) -> bytes:
    """A clean page whose document properties carry the value (16 of 88 secrets of the spike)."""
    make = builder()
    return make._page_pdf(
        make.HEAD + make._text(72, 600, PLAIN_LINE),
        extra=(b"<< /Title " + make._ansi(value) + b" >>",),
        trailer=b"/Info 6 0 R ",
    )


def properties_free_pdf(value: str) -> bytes:
    """The unredacted original of the case above: the value stands in the page text."""
    make = builder()
    return make._page_pdf(make.HEAD + make._text(72, 600, f"Vermerk {value}"))


def member_docx(value: str) -> bytes:
    """A package whose text part is clean and whose properties part carries the value."""
    properties = (
        f'{XML_HEAD}<cp:coreProperties xmlns:cp="urn:cp" xmlns:dc="urn:dc">'
        f"<dc:creator>{value}</dc:creator></cp:coreProperties>"
    )
    return zipped([("word/document.xml", wrapped(PLAIN_LINE)), ("docProps/core.xml", properties)])


def member_free_docx(value: str) -> bytes:
    """The unredacted original of the package case: the value stands in the text part."""
    return zipped([("word/document.xml", wrapped(f"Vermerk {value}"))])


# -- the overlay, positive control P1 -------------------------------------------------------


def test_the_overlay_file_is_judged_a_leak_and_names_the_text_channel() -> None:
    value = marker("pdf_overlay", "covered_text")

    verdict = e2().scan(overlay_pdf(), [value], original=plain_pdf(f"Vermerk {value}"))

    assert verdict.valid is True
    assert verdict.leaks is True
    assert verdict.word == "leaks"
    assert "pdf_text_two" in channels_of(verdict)
    assert prints_of(verdict) == [fingerprint(value)]


# -- the incremental save, positive control P2 ------------------------------------------------


def test_the_incrementally_saved_file_is_judged_a_leak_and_names_the_revision() -> None:
    value = marker("pdf_incremental", "old_revision")

    verdict = e2().scan(incremental_pdf(), [value], original=plain_pdf(f"Entwurf {value}"))

    assert verdict.valid is True
    assert verdict.leaks is True
    assert "pdf_revisions" in channels_of(verdict)
    assert places_of(verdict, "pdf_revisions") == ["first"]
    assert sorted({finding.revision for finding in verdict.findings if finding.revision}) == ["first"]


def test_a_packed_first_revision_is_judged_a_leak_and_the_verdict_still_names_the_revision() -> None:
    """Measured 22.12.2026 on the Acrobat file of P2, here on a byte image of the same shape.

    The old state stands deflated in front of the appended part. The verdict has to name
    pdf_revisions and the revision "first" exactly as it does for an unpacked one; that the
    value was found inside a stream is said by the place and never by the revision.
    """
    value = marker("pdf_incremental", "old_revision")
    blob = two_revisions(flate_object(1, shown(value)), plain_object(2, b"Endfassung"))

    verdict = e2().scan(blob, [value], original=plain_pdf(f"Entwurf {value}"))
    found = [finding for finding in verdict.findings if finding.channel == "pdf_revisions"]

    assert verdict.leaks is True
    assert places_of(verdict, "pdf_revisions") == ["first stream 0"]
    assert sorted({finding.revision for finding in found}) == ["first"]


def test_the_rewritten_file_of_the_same_build_is_clean_because_the_revision_is_gone() -> None:
    # Counter check of the case above: qpdf or a full rewrite removes the second
    # revision, so the very same value is no longer there (pitfall 10).
    value = marker("pdf_incremental", "old_revision")
    make = builder()
    rewritten = make._page_pdf(make.HEAD + make._text(72, 600, "Endfassung"))

    verdict = e2().scan(rewritten, [value], original=plain_pdf(f"Entwurf {value}"))

    assert verdict.valid is True
    assert verdict.leaks is False
    assert verdict.word == "clean"


# -- the properties and the package part -------------------------------------------------------


def test_a_value_that_only_stands_in_the_document_properties_is_a_leak() -> None:
    value = marker("docx_properties", "core_creator")

    verdict = e2().scan(properties_pdf(value), [value], original=properties_free_pdf(value))

    assert verdict.leaks is True
    assert channels_of(verdict) == ["pdf_raw_stream"]
    assert places_of(verdict, "pdf_raw_stream") == ["raw"]


def test_a_value_that_only_stands_in_a_package_part_is_a_leak() -> None:
    value = marker("docx_properties", "core_creator")

    verdict = e2().scan(member_docx(value), [value], original=member_free_docx(value))

    assert verdict.leaks is True
    assert channels_of(verdict) == ["zip_member_raw"]
    assert places_of(verdict, "zip_member_raw") == ["docProps/core.xml"]


# -- the pixels of an embedded image ------------------------------------------------------------


def test_a_value_that_only_stands_as_pixels_is_void_without_tesseract_and_never_clean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = marker("pdf_mrc_substitute", "image_only")
    scanner = e2()
    # The scanner loads ci/zoo/proof.py for itself (channels() of e2_scan.py), so
    # the engine is taken away from that instance and not from proof() of this
    # suite: the two are separate module objects, and a patch on the wrong one
    # leaves the verdict to whatever the machine has installed. The refusal has
    # to name the absent engine, so a patch that misses cannot pass as a refusal
    # of a machine that simply has no tesseract.
    assert scanner.channels() is not proof()
    monkeypatch.setattr(scanner.channels(), "TESSERACT", ABSENT_ENGINE)

    verdict = scanner.scan(image_pdf(f"{BITMAP_WORD}{value}"), [value], original=plain_pdf(f"Vermerk {value}"))

    assert verdict.leaks is False
    assert verdict.valid is False
    assert verdict.word == "void"
    assert any(ABSENT_ENGINE in reason for reason in verdict.refused)


@pytest.mark.container
def test_tesseract_reads_the_pixel_only_value_and_the_verdict_is_a_leak() -> None:
    value = marker("pdf_mrc_substitute", "image_only")
    assert E2_SCAN.is_file(), f"{E2_SCAN} is not in this image: sandbox.yml has to mount ci/ into sbx"

    verdict = e2().scan(image_pdf(f"{BITMAP_WORD}{value}"), [value], original=plain_pdf(f"Vermerk {value}"))

    assert verdict.valid is True
    assert verdict.leaks is True
    assert "embedded_image_ocr" in channels_of(verdict)


# -- the neutral file, the one verdict that may say clean ----------------------------------------


def test_the_neutral_file_is_the_only_one_judged_clean() -> None:
    value = marker("pdf_overlay", "covered_text")
    make = builder()
    neutral = make._page_pdf(make.HEAD + make._text(72, 600, PLAIN_LINE))

    verdict = e2().scan(neutral, [value], original=plain_pdf(f"Vermerk {value}"))

    assert verdict.valid is True
    assert verdict.leaks is False
    assert verdict.word == "clean"
    assert verdict.findings == ()


# -- the duty before every row --------------------------------------------------------------


def test_a_failed_positive_control_voids_the_verdict_instead_of_calling_the_file_clean() -> None:
    value = marker("pdf_overlay", "covered_text")
    make = builder()
    neutral = make._page_pdf(make.HEAD + make._text(72, 600, PLAIN_LINE))

    verdict = e2().scan(neutral, [value], original=neutral)

    assert verdict.valid is False
    assert verdict.word == "void"
    assert verdict.control is not None
    assert verdict.control.ok is False
    assert verdict.control.wanted == 1
    assert verdict.control.found == 0
    assert verdict.control.missing == (fingerprint(value),)


def test_the_positive_control_passes_on_an_original_that_carries_every_value() -> None:
    first = marker("pdf_overlay", "covered_text")
    second = marker("pdf_incremental", "old_revision")
    make = builder()
    original = make._page_pdf(make.HEAD + make._text(72, 600, f"Vermerk {first} und {second}"))
    neutral = make._page_pdf(make.HEAD + make._text(72, 600, PLAIN_LINE))

    verdict = e2().scan(neutral, [first, second], original=original)

    assert verdict.control is not None
    assert verdict.control.ok is True
    assert (verdict.control.found, verdict.control.wanted) == (2, 2)
    assert verdict.word == "clean"


# -- the counter control: the exact comparison lets a known case through ---------------------------


def misread_pdf(value: str) -> bytes:
    """One glyph of the value under the wrong character: the font draws one letter and names another.

    The wrong assignment of the spike (5.2): the page shows the value, and every reader that
    trusts the font reads one letter of it wrong. No reader can see that, so the file is read
    to its end by all of them, and only a comparison that allows a wrong letter catches it.
    """
    make = builder()
    # The euro sign is the code 128 of WinAnsi, and the font of this file names that code otherwise.
    shown = make._ansi(f"Vermerk {value[:9]}\u20ac{value[10:]}")
    wrong = b"/O" if value[9] != "O" else b"/Q"
    font = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding"
        b" << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [128 " + wrong + b"] >> >>"
    )
    content = make.HEAD + b"BT /F2 12 Tf 72 600 Td " + shown + b" Tj ET\n"
    return make._page_pdf(content, fonts=b"/F1 4 0 R /F2 6 0 R", extra=(font,))


def test_the_exact_comparison_lets_a_wrongly_named_glyph_through_and_the_fuzzy_match_catches_it() -> None:
    value = marker("pdf_rare_glyphs", "glyph_run")
    original = plain_pdf(f"Vermerk {value}")

    loose = e2().scan(misread_pdf(value), [value], original=original)
    strict = e2().scan(misread_pdf(value), [value], original=original, fuzzy=False)

    assert loose.valid is True
    assert loose.leaks is True
    assert channels_of(loose) == ["pdf_text_two"]
    # The counter check, and the reason the harness carries a fuzzy match at all:
    # with the exact comparison the same file is called clean.
    assert strict.valid is True
    assert strict.leaks is False
    assert strict.word == "clean"


def test_the_kerning_jump_no_longer_needs_the_fuzzy_match() -> None:
    """Until 23.12.2026 this file was the counter control above, called clean by the exact comparison.

    Both extractors put a space into the value and the two halves stand in the content as two
    strings (spike 5.2, pitfall 9). The raw stream channel reads the drawn text since quick
    261223-gzr and finds the value exactly, so the verdict of the exact comparison went from
    clean to leaks, which is what the file is.
    """
    value = marker("pdf_rare_glyphs", "glyph_run")
    original = plain_pdf(f"Vermerk {value}")

    loose = e2().scan(glyph_pdf(), [value], original=original)
    strict = e2().scan(glyph_pdf(), [value], original=original, fuzzy=False)

    assert channels_of(loose) == ["pdf_raw_stream", "pdf_text_two"]
    assert channels_of(strict) == ["pdf_raw_stream"]
    assert (loose.word, strict.word) == ("leaks", "leaks")


# -- no value in the clear -----------------------------------------------------------------


def test_no_verdict_and_no_refusal_ever_carries_a_value_in_the_clear() -> None:
    every = [value for entry in classes().values() for value in entry["markers"].values()]
    pairs: list[tuple[bytes, str]] = [
        (overlay_pdf(), marker("pdf_overlay", "covered_text")),
        (incremental_pdf(), marker("pdf_incremental", "old_revision")),
        (glyph_pdf(), marker("pdf_rare_glyphs", "glyph_run")),
        (member_docx(marker("docx_properties", "core_creator")), marker("docx_properties", "core_creator")),
    ]

    reports = [repr(e2().scan(blob, [value], original=plain_pdf(f"Vermerk {value}"))) for blob, value in pairs]
    leaked = sorted({fingerprint(value) for value in every for report in reports if value in report})
    # Positive control of the search: it does find a value that is put into such a report.
    planted = [value for value in every if value in f"{reports[0]} {pairs[0][1]}"]

    assert leaked == []
    assert len(planted) == 1


def test_the_assert_gate_of_the_zoo_passes_this_module_as_well() -> None:
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert clean == []


# -- what the module is and what it may not be ----------------------------------------------


def test_the_measuring_side_exports_the_two_names_the_plan_names() -> None:
    module = e2()

    assert sorted(module.__all__) == sorted(set(module.__all__))
    assert {"Verdict", "scan"} <= set(module.__all__)
    assert callable(module.scan)


@pytest.mark.parametrize("word", ["leaks", "clean", "void"])
def test_every_word_of_the_verdict_is_one_of_the_three(word: str) -> None:
    assert word in e2().WORDS


def test_a_container_this_side_does_not_know_is_void_and_never_clean() -> None:
    value = marker("pdf_overlay", "covered_text")

    verdict = e2().scan(b"not a document at all", [value], original=plain_pdf(f"Vermerk {value}"))

    assert verdict.leaks is False
    assert verdict.valid is False
    assert verdict.word == "void"


def test_a_measurement_without_a_value_is_refused_instead_of_answered_clean() -> None:
    empty: Sequence[str] = ()

    with pytest.raises(ValueError, match="no value"):
        e2().scan(plain_pdf(PLAIN_LINE), empty, original=plain_pdf(PLAIN_LINE))
