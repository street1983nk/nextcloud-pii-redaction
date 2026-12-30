"""Environment parsing: broken values fall back, they never stop the container."""

import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from pii_redaction_backend import config
from tests.conftest import BACKEND_ROOT


@pytest.mark.parametrize(("value", "expected"), [("DEBUG", "debug"), (" warning ", "warning"), ("loud", "info")])
def test_log_level_falls_back_to_info(monkeypatch: pytest.MonkeyPatch, value: str, expected: str) -> None:
    monkeypatch.setenv(config.LOG_LEVEL_VARIABLE, value)

    assert config.log_level() == expected


def test_binding_mode_names_the_socket_behind_harp(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HP_SHARED_KEY", "not-a-real-key")
    monkeypatch.setenv("HP_EXAPP_SOCK", "/run/exapp.sock")

    assert config.binding_mode() == "unix socket /run/exapp.sock (HaRP)"
    assert "not-a-real-key" not in config.binding_mode()
    assert config.unusable_startup_variables() == []


def test_binding_mode_names_the_port_without_harp(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_HOST", "0.0.0.0")  # noqa: S104

    assert config.binding_mode() == "tcp 0.0.0.0:23000"


def test_a_port_that_is_not_a_number_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_PORT", "http")

    assert config.unusable_startup_variables() == ["APP_PORT"]


def test_the_version_is_the_one_appapi_announced(monkeypatch: pytest.MonkeyPatch) -> None:
    assert config.app_version() == "0.1.0"
    monkeypatch.delenv("APP_VERSION")
    assert config.app_version() == "unknown"


def test_the_shutdown_deadline_stays_under_the_docker_stop_timeout() -> None:
    assert 0 < config.GRACEFUL_SHUTDOWN_SECONDS < 10


def test_the_storage_root_is_the_persistent_volume(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_PERSISTENT_STORAGE", str(tmp_path))

    assert config.storage_root() == tmp_path
    assert config.work_dir(7) == tmp_path / "work" / "7"
    assert config.state_db_path() == tmp_path / "state.db"


def test_without_a_volume_the_storage_root_is_a_directory_of_our_own(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_PERSISTENT_STORAGE", raising=False)

    assert config.storage_root().name == config.FALLBACK_STORAGE_DIRNAME == "pii_redaction_backend"


@pytest.mark.parametrize("job_id", [0, -1, True])
def test_a_job_id_below_one_has_no_work_directory(job_id: int) -> None:
    with pytest.raises(ValueError, match="job id"):
        config.work_dir(job_id)


def test_the_source_cap_is_256_mib() -> None:
    assert config.MAX_SOURCE_BYTES == 256 * 1024 * 1024 == 268435456


def test_the_index_cap_is_256_mib() -> None:
    assert config.MAX_INDEX_BYTES == 256 * 1024 * 1024 == 268435456


def test_the_language_data_lies_in_the_folder_of_the_debian_packages() -> None:
    assert config.TESSDATA == "/usr/share/tesseract-ocr/5/tessdata"


# -- LEAK-01: the sandbox knows neither the document model nor the producer children ---------------

PACKAGE = "pii_redaction_backend"
PROFILES_MODULE = f"{PACKAGE}.sandbox.profiles"
MODEL_SIDE = (f"{PACKAGE}.index", f"{PACKAGE}.workers")
IMPORT_TIMEOUT_S = 120


def model_side(names: list[str]) -> list[str]:
    """The modules that belong to the document model or to the producer children."""
    return [name for name in names if any(name == root or name.startswith(root + ".") for root in MODEL_SIDE)]


def loaded_by(module: str) -> list[str]:
    """What a fresh, isolated interpreter really holds of this package after one import, sorted."""
    code = (
        "import importlib, json, sys; importlib.import_module(sys.argv[1]); "
        "print(json.dumps(sorted(n for n in sys.modules if n.split('.')[0] == 'pii_redaction_backend')))"
    )
    result = subprocess.run(  # noqa: S603 - a fixed interpreter and a fixed line of code
        [sys.executable, "-I", "-c", code, module],
        check=False,
        timeout=IMPORT_TIMEOUT_S,
        capture_output=True,
    )
    assert result.returncode == 0, result.returncode
    return json.loads(result.stdout)


def import_closure(module: str) -> set[str]:
    """Every module name reachable from module through import lines, those inside functions included.

    First party modules are followed, everything else is named and not opened. The parent
    packages count as well, because importing a module runs their __init__.
    """
    seen: set[str] = set()
    todo = [module]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        if name.split(".")[0] != PACKAGE:
            continue
        todo += [name.rsplit(".", 1)[0]] if "." in name else []
        spec = importlib.util.find_spec(name)
        assert spec is not None, name
        assert spec.origin is not None, name
        path = Path(spec.origin)
        assert path.is_relative_to(BACKEND_ROOT / "src"), path
        package = name if path.name == "__init__.py" else name.rpartition(".")[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                todo += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = importlib.util.resolve_name("." * node.level + (node.module or ""), package)
                todo.append(base)
                if base.split(".")[0] == PACKAGE:
                    # "from package import module" names a module as well.
                    named = [f"{base}.{alias.name}" for alias in node.names]
                    todo += [full for full in named if _is_module(full)]
    return seen


def _is_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        # The parent is a module and no package: the name is a value in it.
        return False


def test_importing_the_profiles_loads_no_document_model_and_no_producer_child() -> None:
    loaded = loaded_by(PROFILES_MODULE)

    assert model_side(loaded) == []
    assert set(loaded) == {
        PACKAGE,
        f"{PACKAGE}.config",
        f"{PACKAGE}.intake",
        f"{PACKAGE}.intake.limits",
        f"{PACKAGE}.sandbox",
        PROFILES_MODULE,
    }
    # Positive control: the same probe does name the index where a module of it is imported.
    assert f"{PACKAGE}.index.store" in model_side(loaded_by(f"{PACKAGE}.index.store"))


def test_no_import_line_leads_from_the_profiles_to_pymupdf_or_the_document_model() -> None:
    closure = import_closure(PROFILES_MODULE)

    assert f"{PACKAGE}.config" in closure
    assert model_side(sorted(closure)) == []
    assert not {"pymupdf", "fitz"} & closure
    # Positive control: the OCR child names pymupdf only inside functions, and the closure sees it.
    assert "pymupdf" in import_closure(f"{PACKAGE}.workers.index_ocr")
