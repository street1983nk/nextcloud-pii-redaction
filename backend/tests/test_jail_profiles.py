"""The fixed sandbox profiles (D-02-05, D-02-07): limits, paths, no process count limit."""

from pathlib import Path

import pytest

from pii_redaction_backend.config import MAX_SOURCE_BYTES
from pii_redaction_backend.index.store import MAX_INDEX_BYTES
from pii_redaction_backend.resources import memory_guard
from pii_redaction_backend.sandbox import profiles
from pii_redaction_backend.sandbox.profiles import GIB, MIB, PROFILES, SYSTEM_READ, Profile, profile_for

SOCKET_ROOT = "/tmp"  # noqa: S108 - the path under test, nothing is written there
FORBIDDEN_PREFIXES = ("/nc_app_pii_redaction_backend_data", "/certs", "/frpc.toml", "/proc")


def forbidden_paths(paths: tuple[str, ...]) -> list[str]:
    """Paths that would let a child read a secret; /proc/self alone is harmless."""
    found = []
    for path in paths:
        if path == "/proc/self" or path.startswith("/proc/self/"):
            continue
        if any(path == prefix or path.startswith(prefix + "/") for prefix in FORBIDDEN_PREFIXES):
            found.append(path)
    return found


def test_there_are_exactly_eight_profiles() -> None:
    assert set(PROFILES) == {"render", "precheck", "sanitize", "soffice", "ocr", "detect", "index", "index_ocr"}


def test_the_profiles_cannot_be_changed_at_run_time() -> None:
    with pytest.raises(TypeError):
        PROFILES["render"] = PROFILES["detect"]  # type: ignore[index]


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_cpu_is_the_wall_clock_plus_five_and_core_is_zero(name: str) -> None:
    profile = PROFILES[name]
    assert profile.name == name
    assert profile.cpu_s == profile.wall_s + 5
    assert profile.core == 0
    assert profile.open_files == (1024 if name == "soffice" else 256)


def test_the_wall_clocks_match_the_research_table() -> None:
    walls = {name: profile.wall_s for name, profile in PROFILES.items()}
    assert walls == {
        "precheck": 60,
        "sanitize": 60,
        "soffice": 120,
        "render": 60,
        "ocr": 120,
        "detect": 3600,
        "index": 510,
        "index_ocr": 120,
    }


def test_every_profile_has_an_address_space_limit() -> None:
    assert [name for name, profile in PROFILES.items() if profile.address_space is None] == []
    for name in ("precheck", "sanitize", "render", "ocr"):
        assert PROFILES[name].address_space == GIB


# Plan 02-28 (AR-02-12): VmPeak in KiB of the detect work in its jail, sandbox run
# 49241106942 of 6154e47; the owner set one cap for both architectures on 2026-12-14.
DETECT_VMPEAK_ARM64_KIB = 6_533_904
DETECT_VMPEAK_AMD64_KIB = 5_676_924


def test_the_detect_cap_is_the_measured_value_of_the_larger_architecture() -> None:
    cap = PROFILES["detect"].address_space
    assert cap == 9728 * MIB
    assert cap == 10_200_547_328
    assert cap % (256 * MIB) == 0
    assert cap >= DETECT_VMPEAK_ARM64_KIB * 1024 * 3 // 2
    assert cap - 256 * MIB < DETECT_VMPEAK_ARM64_KIB * 1024 * 3 // 2  # rounded up by less than one step
    assert cap > DETECT_VMPEAK_AMD64_KIB * 1024 * 3 // 2  # the arm64 value covers amd64 as well
    text = Path(profiles.__file__).read_text(encoding="utf-8")
    for needle in ("VmPeak", "6533904", "5676924", "49241106942", "2026-12-14"):
        assert needle in text, needle


def test_the_detect_wall_clock_covers_the_projection_of_300_pages() -> None:
    # 300 pages at 8 to 11 s each (research, a projection): 2400 to 3300 s.
    assert PROFILES["detect"].wall_s == 3600
    assert PROFILES["detect"].wall_s >= 300 * 11
    assert PROFILES["detect"].cpu_s == 3605


# Quick 261128-st4: VmPeak in KiB of BMBF_BuFI-2024_Hauptband_pdf.odt (arm64, run
# 46167327129), the highest outside the pixel bomb, and of 1800107_pdf.odt (run 46177278034).
BUFI_VMPEAK_KIB = 1_432_624
BOMB_VMPEAK_KIB = 4_576_892


def test_the_soffice_cap_is_the_measured_value_without_the_pixel_bomb() -> None:
    cap = PROFILES["soffice"].address_space
    assert cap == 2304 * MIB
    assert cap == 2_415_919_104
    assert cap % (256 * MIB) == 0
    assert cap >= BUFI_VMPEAK_KIB * 1024 * 3 // 2
    assert cap - 256 * MIB < BUFI_VMPEAK_KIB * 1024 * 3 // 2  # rounded up by less than one step
    assert cap < BOMB_VMPEAK_KIB * 1024 * 3 // 2  # the bomb is excluded on purpose
    text = Path(profiles.__file__).read_text(encoding="utf-8")
    for needle in ("VmPeak", "1432624", "46167327129", "46177278034", "2026-11-28"):
        assert needle in text, needle


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_the_cpu_limit_is_hard_at_once(name: str) -> None:
    # IN-02 of quick 261128-st4 (quick 261128-v47): soft == hard, so the kernel sends SIGKILL at
    # the limit and never SIGXCPU; the runner's SIGXCPU branch is dead and kept as defence.
    from pii_redaction_backend.sandbox import jail

    soft, hard = dict(jail.limits(PROFILES[name]))["RLIMIT_CPU"]
    assert soft == hard == PROFILES[name].cpu_s


def test_the_runner_names_the_dead_sigxcpu_branch_and_the_wall_clock() -> None:
    from pii_redaction_backend.runner import runner

    for function in (runner._child_failure_reason, runner._soffice_out_of_time):
        doc = function.__doc__ or ""
        assert "soft == hard" in doc, function.__name__
        assert "ChildTimeout" in doc, function.__name__


def test_the_runner_names_the_multi_core_oom_corner_of_cpu_s() -> None:
    # Quick 261129-74c, L-3: the RUSAGE_CHILDREN delta and the rare OOM kill read as render_timeout.
    from pii_redaction_backend.runner import runner

    doc = runner._soffice_out_of_time.__doc__ or ""
    for words in ("oosplash", "the shell", "more than one core", "render_timeout"):
        assert words in doc, words
    assert "more than one core" in (runner._child_failure_reason.__doc__ or "")


def test_the_file_size_limits() -> None:
    assert PROFILES["precheck"].file_size == MIB
    assert PROFILES["sanitize"].file_size == 288 * MIB
    assert PROFILES["sanitize"].file_size >= MAX_SOURCE_BYTES * 11 // 10
    for name in ("soffice", "render", "ocr"):
        assert PROFILES[name].file_size == 512 * MIB
    assert PROFILES["detect"].file_size == 64 * MIB


@pytest.mark.parametrize("name", sorted(PROFILES))
def test_no_profile_reaches_a_secret(name: str) -> None:
    profile = PROFILES[name]
    assert forbidden_paths(profile.read_paths) == []
    assert forbidden_paths(profile.write_paths) == []
    assert forbidden_paths(profile.socket_paths) == []


def test_the_secret_rule_fires_on_a_tampered_probe() -> None:
    probe = ("/usr", "/certs/frp/client.key", "/frpc.toml", "/proc/1/environ", "/nc_app_pii_redaction_backend_data/x")
    assert forbidden_paths(probe) == list(probe[1:])
    assert forbidden_paths(("/proc/self/status", "/proc/self")) == []
    assert forbidden_paths(("/proc",)) == ["/proc"]


def test_libreoffice_reads_its_installation_and_the_fonts() -> None:
    soffice = PROFILES["soffice"].read_paths
    assert "/usr/lib/libreoffice" in soffice
    assert "/usr/share/fonts" in soffice
    assert "/usr/lib/libreoffice" not in PROFILES["render"].read_paths


def test_the_python_children_are_marked() -> None:
    assert {name for name, profile in PROFILES.items() if profile.python_child} == {
        "render",
        "precheck",
        "sanitize",
        "detect",
        "index",
        "index_ocr",
    }


def test_an_unknown_profile_is_a_programming_error() -> None:
    assert profile_for("render") is PROFILES["render"]
    with pytest.raises(ValueError, match="unknown sandbox profile"):
        profile_for("unknown")


def test_the_process_count_limit_is_never_set() -> None:
    source = Path(profiles.__file__).read_text(encoding="utf-8")
    code = [line for line in source.splitlines() if not line.lstrip().startswith("#")]
    assert not any("RLIMIT_NPROC" in line for line in code)
    assert "never set" in source


def test_connect_is_refused_for_every_profile() -> None:
    # Owner decisions 17.11.: soffice first (secure-phase SOCKET-CONNECT), then
    # render, precheck and sanitize (R2, sandbox run of df2d2e5). Owner 28.11.:
    # detect too, after the sandbox run 46123496042 of 4fd4b05 (PROFILE-DENY-CONNECT
    # detect/detect ok with the models loaded, amd64 and arm64), and ocr closed as
    # well: the image has no tesseract yet, so its first real run (phase 12) must
    # work under the refusal, the product gate of test_container_soffice.py.
    denied = {name for name, profile in PROFILES.items() if profile.deny_connect}
    assert denied == set(PROFILES)


def test_the_comment_names_the_measurement_that_closed_detect() -> None:
    source = (Path(__file__).parents[1] / "src/pii_redaction_backend/sandbox/profiles.py").read_text(encoding="utf-8")
    assert "46123496042" in source


def test_only_libreoffice_may_create_a_socket_and_only_in_tmp() -> None:
    sockets = {name: profile.socket_paths for name, profile in PROFILES.items() if profile.socket_paths}
    assert sockets == {"soffice": (SOCKET_ROOT,)}
    # No profile writes /tmp itself: the socket rule is the only right there.
    assert all(SOCKET_ROOT not in profile.write_paths for profile in PROFILES.values())


def _comment_above(path: Path, anchor: str) -> str:
    """The comment block right above the first line that starts with anchor."""
    lines = path.read_text(encoding="utf-8").splitlines()
    at = next(number for number, line in enumerate(lines) if line.strip().startswith(anchor))
    block: list[str] = []
    for line in reversed(lines[:at]):
        if not line.strip().startswith("#"):
            break
        block.append(line)
    return "\n".join(reversed(block))


def test_the_index_profile_is_closed_and_capped() -> None:
    index = PROFILES["index"]
    assert index.deny_connect is True
    assert index.address_space is not None
    assert index.address_space == 1024 * MIB
    assert index.file_size >= MAX_INDEX_BYTES
    assert index.python_child is True
    assert index.wall_s == 510
    assert index.write_paths == ()


# Plan 03-17 (AR-03-09): VmPeak and peak RSS in KiB of the index child on the real
# corpus, sandbox run 49851687229 of 5879d13; the owner set one cap for both
# architectures on 2026-12-17. The duration is the worst measured one per page
# inside MAX_PAGES (real/1800107.pdf: 93923 ms for 112 pages on arm64).
INDEX_VMPEAK_ARM64_KIB = 559_316
INDEX_VMPEAK_AMD64_KIB = 535_044
INDEX_VMHWM_AMD64_KIB = 503_560
INDEX_MS_PER_PAGE_ARM64 = 93_923 / 112
INDEX_MAX_PAGES = 300


def test_the_index_cap_is_the_measured_value_of_the_larger_architecture() -> None:
    cap = PROFILES["index"].address_space
    assert cap == 1024 * MIB
    assert cap % (256 * MIB) == 0
    assert cap >= INDEX_VMPEAK_ARM64_KIB * 1024 * 3 // 2
    assert cap - 256 * MIB < INDEX_VMPEAK_ARM64_KIB * 1024 * 3 // 2  # rounded up by less than one step
    assert cap > INDEX_VMPEAK_AMD64_KIB * 1024 * 3 // 2  # the arm64 value covers amd64 as well
    profile_comment = _comment_above(Path(profiles.__file__), '"index": _profile(')
    for needle in ("VmPeak", "559316", "535044", "49851687229", "2026-12-17"):
        assert needle in profile_comment, needle
    assert "Startwert" not in profile_comment


def test_the_index_wall_clock_covers_the_measured_page_cost_of_300_pages() -> None:
    wall = PROFILES["index"].wall_s
    assert wall == 510
    assert wall % 30 == 0
    projected_s = INDEX_MS_PER_PAGE_ARM64 * INDEX_MAX_PAGES / 1000
    assert wall >= 2 * projected_s
    assert wall - 30 < 2 * projected_s  # rounded up by less than one step
    assert PROFILES["index"].cpu_s == 515


def test_the_index_need_is_the_measured_peak_rss() -> None:
    need = memory_guard.NEED["index"]
    assert need == 640 * MIB
    assert need % (64 * MIB) == 0
    assert need >= INDEX_VMHWM_AMD64_KIB * 1024 * 5 // 4
    assert need - 64 * MIB < INDEX_VMHWM_AMD64_KIB * 1024 * 5 // 4  # rounded up by less than one step
    need_comment = _comment_above(Path(memory_guard.__file__), '"index":')
    for needle in ("VmHWM", "503560", "49851687229", "2026-12-17"):
        assert needle in need_comment, needle
    assert "Startwert" not in need_comment


# The tessdata folder of the Debian packages, written out here and not taken
# from workers/index_ocr.py (Gegenprobe-Regel).
TESSDATA_PATH = "/usr/share/tesseract-ocr/5/tessdata"


def test_the_index_ocr_profile_is_closed_capped_and_reads_tessdata() -> None:
    ocr = PROFILES["index_ocr"]
    assert ocr.deny_connect is True
    assert ocr.address_space is not None
    assert ocr.address_space == 1536 * MIB
    assert ocr.file_size == 64 * MIB
    assert ocr.python_child is True
    assert ocr.wall_s == 120
    assert ocr.write_paths == ()
    assert TESSDATA_PATH in ocr.read_paths
    assert set(SYSTEM_READ) <= set(ocr.read_paths)


# Plan 03-17 (AR-03-10): VmPeak and peak RSS in KiB of one OCR child on
# fixture/pdf_ocr_large.pdf page 1, the same sandbox run 49851687229.
OCR_VMPEAK_ARM64_KIB = 893_068
OCR_VMPEAK_AMD64_KIB = 892_192
OCR_VMHWM_AMD64_KIB = 666_052
OCR_LONGEST_PAGE_MS = 21_436


def test_the_index_ocr_cap_is_the_measured_value_of_the_larger_architecture() -> None:
    cap = PROFILES["index_ocr"].address_space
    assert cap == 1536 * MIB
    assert cap % (256 * MIB) == 0
    assert cap >= OCR_VMPEAK_ARM64_KIB * 1024 * 3 // 2
    assert cap - 256 * MIB < OCR_VMPEAK_ARM64_KIB * 1024 * 3 // 2  # rounded up by less than one step
    assert cap > OCR_VMPEAK_AMD64_KIB * 1024 * 3 // 2  # the arm64 value covers amd64 as well
    profile_comment = _comment_above(Path(profiles.__file__), '"index_ocr": _profile(')
    for needle in ("VmPeak", "893068", "892192", "49851687229", "2026-12-17", "L-02-13"):
        assert needle in profile_comment, needle
    assert "Startwert" not in profile_comment


def test_the_index_ocr_wall_clock_stays_at_the_measured_page_cost() -> None:
    # One page, not a whole file: the longest measured page used 18 percent of it.
    assert PROFILES["index_ocr"].wall_s == 120
    assert PROFILES["index_ocr"].wall_s * 1000 > 5 * OCR_LONGEST_PAGE_MS


def test_the_index_ocr_need_is_the_measured_peak_rss() -> None:
    need = memory_guard.NEED["index_ocr"]
    assert need == 832 * MIB
    assert need % (64 * MIB) == 0
    assert need >= OCR_VMHWM_AMD64_KIB * 1024 * 5 // 4
    assert need - 64 * MIB < OCR_VMHWM_AMD64_KIB * 1024 * 5 // 4  # rounded up by less than one step
    need_comment = _comment_above(Path(memory_guard.__file__), '"index_ocr":')
    for needle in ("VmHWM", "666052", "49851687229", "2026-12-17"):
        assert needle in need_comment, needle
    assert "Startwert" not in need_comment


def test_the_tesseract_cli_profile_ocr_is_unchanged_by_plan_03_12() -> None:
    # The values of "ocr" before plan 03-12 (commit 738f0d1), written out field by field.
    assert PROFILES["ocr"] == Profile(
        name="ocr",
        wall_s=120.0,
        cpu_s=125,
        address_space=1024 * 1024 * 1024,
        file_size=512 * 1024 * 1024,
        open_files=256,
        read_paths=(
            "/usr",
            "/lib",
            "/lib64",
            "/etc",
            "/app/.venv",
            "/app",
            "/dev/null",
            "/dev/urandom",
        ),
        write_paths=(),
        python_child=False,
        core=0,
        socket_paths=(),
        deny_connect=True,
    )
