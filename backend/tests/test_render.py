"""Every page as PNG plus meta.json, and the LibreOffice command line.

The render child is called in process here (main(argv)); in the container it
runs as python -I -m pii_redaction_backend.workers.render. LibreOffice is not
installed on the development machine, so soffice is checked by its argument
list here and for real in CI (plan 15).
"""

import json
import random
from pathlib import Path

import pymupdf
import pytest

from pii_redaction_backend.intake import limits
from pii_redaction_backend.workers import child, render, soffice
from tests.conftest import link_folder, real_profile_root, undeletable

A4: tuple[float, float] = (595, 842)
# 4500 pt square: about 56 megapixels at 120 dpi, over MAX_RENDER_PIXELS (50 MP).
LARGE: tuple[float, float] = (4500, 4500)
# 14 400 pt square: still over 50 MP at MIN_DPI (7200 x 7200 px), so not renderable.
HUGE: tuple[float, float] = (14_400, 14_400)


def _pdf(path: Path, sizes: list[tuple[float, float]]) -> Path:
    document = pymupdf.open()
    for number, (width, height) in enumerate(sizes, start=1):
        page = document.new_page(width=width, height=height)
        page.insert_text((72, 100), f"Testseite {number}")
    document.save(path)
    document.close()
    return path


def _meta(folder: Path) -> dict[str, object]:
    return json.loads((folder / "meta.json").read_text(encoding="utf-8"))


def _png_size(path: Path) -> tuple[int, int]:
    """Width and height out of the IHDR chunk, without any image library."""
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    assert head[12:16] == b"IHDR"
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def _pngs(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.glob("page-*.png"))


def test_every_page_becomes_a_png_with_the_meta_of_page_one(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "in.pdf", [A4, A4, A4])
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 0

    assert _pngs(out) == ["page-1.png", "page-2.png", "page-3.png"]
    for number in (1, 2, 3):
        assert (out / f"page-{number}.png").read_bytes().startswith(b"\x89PNG")
    meta = _meta(out)
    assert set(meta) == {"pages", "width", "height", "reduced"}
    assert meta["pages"] == 3
    width, height = meta["width"], meta["height"]
    assert isinstance(width, int)
    assert isinstance(height, int)
    assert 985 <= width <= 1000, "A4 at 120 dpi is about 992 px wide"
    assert height > width
    assert meta["reduced"] == []


def test_a_page_over_the_pixel_cap_is_rendered_with_a_lower_dpi(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "in.pdf", [A4, LARGE])
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 0

    assert _meta(out)["reduced"] == [2]
    width, height = _png_size(out / "page-2.png")
    # Read back from the PNG header itself, not from the formula of the child.
    assert width * height <= limits.MAX_RENDER_PIXELS
    # The lowered dpi is the largest under the cap: 113 dpi for 4500 pt, so
    # the side is well above what MIN_DPI would give (2250 px).
    assert width >= 7000


# The longest page the pre-check lets through, as narrow as a till receipt: 16 megapixels
# at 120 dpi, but 24 000 px high.
STRIPS: dict[str, tuple[float, float]] = {"high": (200, 14_400), "wide": (14_400, 200)}


@pytest.mark.parametrize("strip", STRIPS.values(), ids=STRIPS)
def test_a_page_over_the_side_cap_is_rendered_with_a_lower_dpi(tmp_path: Path, strip: tuple[float, float]) -> None:
    source = _pdf(tmp_path / "in.pdf", [strip, A4, strip])
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 0

    meta = _meta(out)
    assert meta["reduced"] == [1, 3]
    for number in (1, 3):
        size = _png_size(out / f"page-{number}.png")
        # The lowered dpi is the largest under the cap: 100 dpi for 14 400 pt.
        assert limits.MAX_RENDER_SIDE - 200 < max(size) <= limits.MAX_RENDER_SIDE
    assert (meta["width"], meta["height"]) == _png_size(out / "page-1.png")


def _noisy(path: Path, size: tuple[float, float]) -> Path:
    """A page like a large photo or a colour scan: hardly anything in it can be compressed."""
    width, height = 1400, 2000
    samples = random.Random(4).randbytes(width * height * 3)  # noqa: S311 the same noise in every run, no secret
    noise = pymupdf.Pixmap(pymupdf.csRGB, width, height, samples, False)
    with pymupdf.open() as document:
        page = document.new_page(width=size[0], height=size[1])
        page.insert_image(page.rect, pixmap=noise)
        document.new_page(width=A4[0], height=A4[1])
        document.save(path)
    return path


A1 = (1684.0, 2384.0)


def test_a_page_whose_image_has_too_many_bytes_is_rendered_with_a_lower_dpi(tmp_path: Path) -> None:
    """The PHP app shows no image over its cap, but the copy could be asked for without a look at the page."""
    source = _noisy(tmp_path / "in.pdf", A1)
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 0

    size = (out / "page-1.png").stat().st_size
    assert limits.MAX_RENDER_BYTES // 2 < size <= limits.MAX_RENDER_BYTES, "small enough, and no smaller than needed"
    meta = _meta(out)
    assert meta["reduced"] == [1]
    assert (meta["width"], meta["height"]) == _png_size(out / "page-1.png")


def test_a_page_with_too_many_bytes_even_at_the_lowest_dpi_ends_the_render(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(render, "MAX_RENDER_BYTES", 10_000)
    source = _noisy(tmp_path / "in.pdf", A4)
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 2
    assert list(out.iterdir()) == []


def test_the_side_cap_holds_for_the_meta_of_a_document_over_the_page_cap(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "in.pdf", [STRIPS["high"]] + [A4] * limits.MAX_PAGES)
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 0

    height = _meta(out)["height"]
    assert isinstance(height, int)
    assert height <= limits.MAX_RENDER_SIDE


def test_the_side_cap_is_for_the_review_image_and_takes_no_dpi_from_the_ocr(tmp_path: Path) -> None:
    """workers/index_ocr.py asks without it: a lower dpi there reads less of the page."""
    with pymupdf.open(_pdf(tmp_path / "in.pdf", [(200, 7000)])) as document:
        assert render.page_dpi(document[0], 300) == 300
        assert render.page_dpi(document[0], 300, limits.MAX_RENDER_SIDE) < 300


def test_a_document_over_the_page_cap_writes_only_meta(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "in.pdf", [A4] * (limits.MAX_PAGES + 1))
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 0

    assert _pngs(out) == []
    meta = _meta(out)
    assert meta["pages"] == limits.MAX_PAGES + 1
    width = meta["width"]
    assert isinstance(width, int)
    assert 985 <= width <= 1000
    assert meta["reduced"] == []


def test_a_failure_on_page_k_removes_the_pages_already_written(tmp_path: Path) -> None:
    source = _pdf(tmp_path / "in.pdf", [A4, A4, HUGE])
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 2

    assert _pngs(out) == []
    assert not (out / "meta.json").exists()


def test_a_broken_file_ends_with_exit_two_and_no_output(tmp_path: Path) -> None:
    source = tmp_path / "broken.pdf"
    source.write_bytes(b"%PDF-1.7 this is not a pdf")
    out = tmp_path / "out"
    out.mkdir()

    assert render.main([str(source), str(out), "120"]) == 2
    assert list(out.iterdir()) == []


def test_wrong_arguments_end_with_exit_two(tmp_path: Path) -> None:
    assert render.main([]) == 2
    assert render.main([str(tmp_path / "a.pdf"), str(tmp_path), "zero"]) == 2
    assert render.main([str(tmp_path / "a.pdf"), str(tmp_path), "20"]) == 2


@pytest.mark.parametrize("number", [1, 2, 300])
def test_page_name_is_built_from_the_whole_number(number: int) -> None:
    assert render.page_name(number) == f"page-{number}.png"


@pytest.mark.parametrize("number", [0, -1, True, "1", 1.0])
def test_page_name_refuses_anything_but_a_positive_int(number: object) -> None:
    with pytest.raises(ValueError, match="page"):
        render.page_name(number)  # type: ignore[arg-type]


def test_the_soffice_command_is_exactly_the_documented_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(soffice, "PROFILE_ROOT", real_profile_root())
    source = tmp_path / "in.docx"
    outdir = tmp_path / "out"

    assert soffice.command(source, outdir, "17") == [
        "/usr/bin/soffice",
        "--headless",
        "--norestore",
        "--nolockcheck",
        "--nodefault",
        "--nologo",
        "-env:UserInstallation=file:///tmp/lo-17",
        "--convert-to",
        "pdf:writer_pdf_Export",
        "--outdir",
        str(outdir),
        str(source),
    ]


@pytest.mark.parametrize("job_id", ["", "1a", "../x", "-1", "1 2"])
def test_a_job_id_that_is_not_digits_is_refused(tmp_path: Path, job_id: str) -> None:
    with pytest.raises(ValueError, match="digits"):
        soffice.command(tmp_path / "in.odt", tmp_path, job_id)


# -- the soffice call (plan 02-08) ------------------------------------------------------


async def test_convert_hands_libreoffice_a_tmpdir_inside_its_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    async def fake_run_child(args: list[str], **kwargs: object) -> None:
        seen.update(kwargs)
        seen["profile_existed"] = (tmp_path / "lo-5" / "tmp").is_dir()
        seen["profile_folders"] = sorted(path.name for path in (tmp_path / "lo-5").iterdir())
        seen["seeded"] = (tmp_path / "lo-5" / "user" / soffice.TEMPLATE_MARKER).read_bytes()
        (tmp_path / "out" / "in.pdf").write_bytes(b"%PDF-1.7\n")

    template = tmp_path / "template"
    (template / "user").mkdir(parents=True)
    # A registry like the one LibreOffice writes on its first start (plan 02-17 merges into it).
    (template / "user" / soffice.TEMPLATE_MARKER).write_bytes(
        b'<oor:items xmlns:oor="http://openoffice.org/2001/registry">\n'
        b'<item oor:path="/org.openoffice.Setup/Office"><prop oor:name="ooSetupInstCompleted" oor:op="fuse">'
        b"<value>true</value></prop></item>\n</oor:items>\n"
    )
    monkeypatch.setattr(soffice, "PROFILE_TEMPLATE", str(template))
    monkeypatch.setattr(soffice, "PROFILE_ROOT", str(tmp_path))
    monkeypatch.setattr(soffice, "run_child", fake_run_child)

    pdf = await soffice.convert(tmp_path / "in.docx", tmp_path / "out", "5")

    assert pdf == tmp_path / "out" / "in.pdf"
    assert seen["profile"] == "soffice"
    profile = tmp_path / "lo-5"
    # Only TMPDIR: HOME and XDG stay closed until a run proves them needed.
    assert seen["extra_env"] == {"TMPDIR": str(profile / "tmp")}
    # The template copy is in place before the start (plan 02-16), next to TMPDIR.
    assert seen["profile_folders"] == ["tmp", "user"]
    # The template copy with the hardening of the job profile (plan 02-17, test_soffice_profile.py).
    seeded = seen["seeded"]
    assert isinstance(seeded, bytes)
    assert b"ooSetupInstCompleted" in seeded
    assert b"DisableMacrosExecution" in seeded
    assert seen["write"] == (str(tmp_path / "out"), str(profile))
    assert seen["diagnose"] is True
    assert seen["tail_lines"] == child.SOFFICE_TAIL_LINES
    assert seen["profile_existed"] is True
    # The profile with its temporary folder is gone after the run.
    assert not (tmp_path / "lo-5").exists()


# The removal of the LibreOffice pipe sockets is covered in test_soffice_ipc.py
# (name rule, and the real removal with the uid of the running process).


def test_the_real_soffice_profile_folders_pass_the_child_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(soffice, "PROFILE_ROOT", real_profile_root())
    # The values convert() hands over with the real PROFILE_ROOT are exactly
    # what child.child_env lets through for the soffice profile.
    profile = soffice.job_profile("5")
    env = {key: f"{profile.as_posix()}/{name}" for key, name in soffice.PROFILE_FOLDERS.items()}
    assert set(env) == child.SOFFICE_ENV
    assert child.child_env(env, profile="soffice") == {**child.SAFE_ENV, **env}


# -- leftover profiles (plan 04-42) -------------------------------------------------------


def _profile(root: Path, name: str) -> Path:
    """A profile folder with a file deep inside, as LibreOffice leaves its recovery copies."""
    folder = root / name
    (folder / "user" / "backup").mkdir(parents=True)
    (folder / "user" / "backup" / "copy.docx").write_bytes(b"part of a document")
    return folder


@pytest.fixture
def profiles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setattr(soffice, "PROFILE_ROOT", str(root))
    return root


def test_the_sweep_takes_every_profile_and_nothing_else(profiles: Path) -> None:
    for name in ("lo-5", "lo-0", "lo-1234567890"):
        _profile(profiles, name)
    # One character beside the rule each; the last one ends in a digit that is not ASCII.
    others = {"lo-abc", "lo-5x", "xlo-5", "lo-", "lo-5.old", "LO-6", "lo--5", "other", "lo-\u0665"}
    for name in others:
        _profile(profiles, name)
    _profile(profiles / "other", "lo-6")
    (profiles / "lo-9").write_bytes(b"a file, no profile")

    soffice.sweep_profiles()

    assert {path.name for path in profiles.iterdir()} == others | {"lo-9"}
    assert (profiles / "other" / "lo-6" / "user" / "backup" / "copy.docx").is_file()


def test_the_sweep_never_follows_a_link(tmp_path: Path, profiles: Path) -> None:
    target = _profile(tmp_path, "elsewhere")
    link_folder(profiles / "lo-7", target)
    _profile(profiles, "lo-8")

    soffice.sweep_profiles()

    assert (target / "user" / "backup" / "copy.docx").read_bytes() == b"part of a document"
    assert not (profiles / "lo-8").exists()


def test_a_profile_that_cannot_go_does_not_keep_the_others(profiles: Path) -> None:
    held = _profile(profiles, "lo-2")
    for name in ("lo-1", "lo-3"):
        _profile(profiles, name)

    with undeletable(held):
        soffice.sweep_profiles()
        assert {path.name for path in profiles.iterdir()} == {"lo-2"}
    soffice.sweep_profiles()

    assert list(profiles.iterdir()) == []


def test_one_entry_that_cannot_go_does_not_keep_the_rest_of_its_profile(profiles: Path) -> None:
    folder = profiles / "lo-4"
    for name in ("a", "m", "z"):
        (folder / name).mkdir(parents=True)
        (folder / name / "copy.docx").write_bytes(b"part of a document")
    (folder / "zz.docx").write_bytes(b"part of a document")

    with undeletable(folder / "m"):
        soffice.remove_profile(folder)
        left = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
        assert {"m/keep"} <= left <= {"m/keep", "m/copy.docx"}


def test_the_sweep_of_a_missing_root_is_quiet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(soffice, "PROFILE_ROOT", str(tmp_path / "missing"))
    soffice.sweep_profiles()
