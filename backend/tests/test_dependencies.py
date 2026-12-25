"""Static checks of the runtime pins, the torch index and the pytest markers (plan 02-02).

- Every runtime dependency is pinned with "==", no ranges.
- The detection stack and the two document libraries stand at exactly the
  versions the owner cleared on 17.11.2026 (package gate). transformers is 5.27.0
  and not the spike's 4.57.6: 4.57.6 carries six advisories, and 5.22.1 carries
  CVE-2026-145808 (owner approval 22.12.2026 to lift the floor).
- gliner2 never comes with its [local] extra (that one pulls peft).
- torch comes only from the PyTorch CPU index, declared explicit, and the lock
  file names that index for every torch entry: PyPI's torch pulls CUDA.
- The container and linux markers are registered, and python.yml leaves the
  container tests out (they run in the test stage of the image).
- The four measuring packages of phase 4 (pypdf, pdfminer.six, rapidfuzz,
  cryptography) stand in the dev group at the versions the owner cleared on
  18.12.2026, in no runtime dependency, and no module under src/ imports one.
- The lock holds the owner's two-week rule: a fixed exclude-newer cut-off in
  [tool.uv], recorded in uv.lock, and no locked file uploaded after it.

Every rule is a *_findings function with a self test on a falsified probe, the
pattern of tests/test_dockerfile.py.
"""

import ast
import datetime as dt
import re
import tomllib
from collections.abc import Iterable
from pathlib import Path

from tests.conftest import BACKEND_ROOT, REPO_ROOT, repo_text


def read_pyproject_text() -> str:
    return repo_text(BACKEND_ROOT / "pyproject.toml")


def read_pyproject() -> dict:
    return tomllib.loads(read_pyproject_text())


def read_lock() -> str:
    return repo_text(BACKEND_ROOT / "uv.lock")


def read_python_yml() -> str:
    return repo_text(REPO_ROOT / ".github" / "workflows" / "python.yml")


CPU_INDEX = "https://download.pytorch.org/whl/cpu"

STACK = {
    "presidio-analyzer": "2.2.366",
    "spacy": "3.8.18",
    "gliner2": "2.2.0",  # owner cleared on 2026-12-23 (detection counter-check green)
    "torch": "2.15.0",
    "transformers": "5.27.0",
    "huggingface-hub": "2.4.0",
    "tokenizers": "0.23.3",
    "safetensors": "0.8.0",
    "numpy": "2.4.6",
    "pikepdf": "10.17.0",
    "lxml": "6.1.3",
}

REQUIRED_MARKERS = ("container", "linux")


def dependencies(pyproject: dict) -> list[str]:
    return list(pyproject["project"]["dependencies"])


def range_findings(deps: list[str]) -> list[str]:
    """Every runtime dependency is name[extras]==version and nothing else."""
    return [dep for dep in deps if not re.fullmatch(r"[A-Za-z0-9_.-]+(\[[A-Za-z0-9_,.-]+\])?==[A-Za-z0-9_.+]+", dep)]


def stack_findings(deps: list[str]) -> list[str]:
    """Each stack package stands exactly once, with exactly the cleared version."""
    pins: dict[str, list[str]] = {}
    for dep in deps:
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==(\S+)", dep)
        if match:
            pins.setdefault(match.group(1).lower(), []).append(match.group(2))
    findings = []
    for name, version in STACK.items():
        found = pins.get(name, [])
        if found != [version]:
            findings.append(f"{name}: expected =={version}, found {found}")
    return findings


def local_extra_findings(deps: list[str]) -> list[str]:
    """gliner2 without any extra that pulls the training stack."""
    return [dep for dep in deps if re.match(r"gliner2\s*\[", dep)]


def torch_index_findings(pyproject: dict, lock: str) -> list[str]:
    """torch from the explicit CPU index only, in pyproject and in every lock entry."""
    findings = []
    uv = pyproject.get("tool", {}).get("uv", {})
    source = uv.get("sources", {}).get("torch", {})
    index_name = source.get("index") if isinstance(source, dict) else None
    indexes = [index for index in uv.get("index", []) if index.get("name") == index_name]
    if index_name is None or len(indexes) != 1:
        findings.append("torch has no index source")
    else:
        if indexes[0].get("url") != CPU_INDEX:
            findings.append(f"torch index url is {indexes[0].get('url')}")
        if indexes[0].get("explicit") is not True:
            findings.append("torch index is not explicit")
    blocks = [block for block in lock.split("[[package]]") if re.search(r'^name = "torch"$', block, re.MULTILINE)]
    if not blocks:
        findings.append("torch missing in uv.lock")
    for block in blocks:
        match = re.search(r'^source = \{ registry = "([^"]+)" \}$', block, re.MULTILINE)
        if match is None or match.group(1) != CPU_INDEX:
            findings.append(f"uv.lock torch source is {match.group(1) if match else None}")
    return findings


def marker_findings(pyproject: dict) -> list[str]:
    markers = pyproject.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("markers", [])
    names = {marker.split(":", 1)[0].strip() for marker in markers}
    return [f"marker {name} not registered" for name in REQUIRED_MARKERS if name not in names]


def container_filter_findings(workflow: str) -> list[str]:
    """The pytest step of python.yml deselects the container tests."""
    runs = [line for line in workflow.splitlines() if re.search(r"^\s*(?:run: )?uv run pytest\b", line)]
    if len(runs) != 1:
        return [f"expected one pytest step, found {len(runs)}"]
    return [] if '-m "not container"' in runs[0] else ["pytest step keeps the container tests"]


def test_runtime_pins_are_exact() -> None:
    assert range_findings(dependencies(read_pyproject())) == []


def test_the_range_rule_fires() -> None:
    assert range_findings(["lxml>=6.1.3", "torch==2.15.0", "spacy~=3.8"]) == ["lxml>=6.1.3", "spacy~=3.8"]


def test_detection_stack_is_pinned() -> None:
    assert stack_findings(dependencies(read_pyproject())) == []


def test_the_stack_rule_fires() -> None:
    deps = [dep.replace("transformers==5.27.0", "transformers==4.57.6") for dep in dependencies(read_pyproject())]
    deps = [dep for dep in deps if not dep.startswith("pikepdf")]
    assert stack_findings(deps) == [
        "transformers: expected ==5.27.0, found ['4.57.6']",
        "pikepdf: expected ==10.17.0, found []",
    ]


def test_gliner2_has_no_local_extra() -> None:
    assert local_extra_findings(dependencies(read_pyproject())) == []
    assert "gliner2[" not in read_pyproject_text()


def test_the_local_extra_rule_fires() -> None:
    assert local_extra_findings(["gliner2[local]==2.1.0"]) == ["gliner2[local]==2.1.0"]


def test_torch_comes_from_the_cpu_index() -> None:
    assert torch_index_findings(read_pyproject(), read_lock()) == []


def test_the_torch_index_rule_fires() -> None:
    probe = tomllib.loads(read_pyproject_text().replace("explicit = true", "explicit = false"))
    assert torch_index_findings(probe, read_lock()) == ["torch index is not explicit"]
    pypi_lock = read_lock().replace(
        f'source = {{ registry = "{CPU_INDEX}" }}', 'source = { registry = "https://pypi.org/simple" }'
    )
    assert "uv.lock torch source is https://pypi.org/simple" in torch_index_findings(read_pyproject(), pypi_lock)
    no_source = tomllib.loads(read_pyproject_text().replace('torch = { index = "pytorch-cpu" }', ""))
    assert torch_index_findings(no_source, read_lock()) == ["torch has no index source"]


def test_container_and_linux_markers_are_registered() -> None:
    assert marker_findings(read_pyproject()) == []
    assert container_filter_findings(read_python_yml()) == []


def test_the_marker_rules_fire() -> None:
    probe = tomllib.loads(re.sub(r'\s+"linux: [^"]*",', "", read_pyproject_text()))
    assert marker_findings(probe) == ["marker linux not registered"]
    assert container_filter_findings(read_python_yml().replace(' -m "not container"', "")) == [
        "pytest step keeps the container tests"
    ]


def exclude_newer_findings(pyproject: dict, lock: str) -> list[str]:
    """Owner rule 17.11.2026: a fixed exclude-newer cut-off, recorded in the lock, held by every file.

    No per-package exception (exclude-newer-package), so torch from the CPU index
    falls under the same cut-off; that index reports upload-time for its wheels.
    """
    uv = pyproject.get("tool", {}).get("uv", {})
    cutoff = uv.get("exclude-newer")
    if not isinstance(cutoff, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", cutoff):
        return [f"exclude-newer is not a fixed UTC timestamp: {cutoff!r}"]
    findings = []
    if "exclude-newer-package" in uv:
        findings.append("exclude-newer-package exempts packages from the cut-off")
    if f'exclude-newer = "{cutoff}"' not in lock.split("[[package]]", 1)[0]:
        findings.append("uv.lock was not resolved with this exclude-newer")
    # Same format on both sides, so string order is time order up to the seconds.
    findings += [
        f"file uploaded {stamp}, after the cut-off"
        for stamp in re.findall(r'upload-time = "([^"]+)"', lock)
        if stamp[:19] >= cutoff[:19]
    ]
    return findings


def test_the_lock_holds_the_two_week_rule() -> None:
    assert exclude_newer_findings(read_pyproject(), read_lock()) == []


def test_the_exclude_newer_rule_fires() -> None:
    text, pyproject, lock = read_pyproject_text(), read_pyproject(), read_lock()
    cutoff = pyproject["tool"]["uv"]["exclude-newer"]
    no_cutoff = tomllib.loads(text.replace(f'exclude-newer = "{cutoff}"', ""))
    assert exclude_newer_findings(no_cutoff, lock) == ["exclude-newer is not a fixed UTC timestamp: None"]
    relative = tomllib.loads(text.replace(f'exclude-newer = "{cutoff}"', 'exclude-newer = "2 weeks"'))
    assert exclude_newer_findings(relative, lock) == ["exclude-newer is not a fixed UTC timestamp: '2 weeks'"]
    # Both stamps come from the cut-off itself, so moving it forward never makes
    # this control stop firing: one file exactly at the cut-off (the check reads
    # >=, so it counts as after it) and one a day later.
    boundary = cutoff
    later = (dt.datetime.strptime(cutoff, "%Y-%m-%dT%H:%M:%SZ") + dt.timedelta(days=1)).strftime(
        "%Y-%m-%dT%H:%M:%S.491Z"
    )
    for stamp in (boundary, later):
        young = lock.replace('upload-time = "2026-10-28T13:19:05Z"', f'upload-time = "{stamp}"', 1)
        assert young != lock, "the real upload-time of the control is no longer in the lock"
        assert exclude_newer_findings(pyproject, young) == [f"file uploaded {stamp}, after the cut-off"]
    stale = lock.replace(f'exclude-newer = "{cutoff}"', "", 1)
    assert exclude_newer_findings(pyproject, stale) == ["uv.lock was not resolved with this exclude-newer"]
    exempt = tomllib.loads(
        text.replace(
            f'exclude-newer = "{cutoff}"', f'exclude-newer = "{cutoff}"\nexclude-newer-package = {{ torch = false }}'
        )
    )
    assert exclude_newer_findings(exempt, lock) == ["exclude-newer-package exempts packages from the cut-off"]


def read_security_yml() -> str:
    return repo_text(REPO_ROOT / ".github" / "workflows" / "security.yml")


def audit_order_findings(workflow: str) -> list[str]:
    """security.yml drops the +cpu tag between the export and the audit, or --strict stops on torch."""
    steps = [
        workflow.find("uv export"),
        workflow.find(r"torch==\1 "),
        workflow.find("pip-audit --strict"),
    ]
    if -1 in steps:
        return ["export, +cpu strip or strict audit missing"]
    return [] if steps == sorted(steps) else ["the +cpu strip does not sit between export and audit"]


def test_the_audit_sees_torch_under_its_upstream_version() -> None:
    assert audit_order_findings(read_security_yml()) == []
    # The sed expression of the workflow, applied to the line uv export writes.
    line = "torch==2.15.0+cpu ; sys_platform != 'darwin' \\"
    assert re.sub(r"^torch==([0-9.]+)\+cpu ", r"torch==\1 ", line) == "torch==2.15.0 ; sys_platform != 'darwin' \\"


def test_the_audit_order_rule_fires() -> None:
    assert audit_order_findings(read_security_yml().replace(r"torch==\1 ", "")) == [
        "export, +cpu strip or strict audit missing"
    ]


# The one advisory the audit is allowed to pass over, owner approval 22.12.2026.
# CVE-2026-137940 hits Pillow 13.0.0, the newest Pillow there is, so the
# advisory names no fix version and there is nothing to upgrade to; the flaw
# sits in ImageMath, which neither src/ nor pikepdf ever calls. The reason this
# list is pinned here is the one way such an exception goes wrong: it grows. A
# second entry, added in a hurry to get a build green, would pass unnoticed
# otherwise.
IGNORED_VULNS = ("CVE-2026-137940",)


def ignore_findings(workflow: str) -> list[str]:
    """Every --ignore-vuln in security.yml names an advisory this file knows, and both audits agree."""
    ignored = re.findall(r"--ignore-vuln (\S+)", workflow)
    audits = workflow.count("pip-audit --strict")
    findings = [f"advisory {vuln} is ignored but not cleared here" for vuln in ignored if vuln not in IGNORED_VULNS]
    if len(ignored) != audits * len(IGNORED_VULNS):
        findings.append(f"{audits} audits carry {len(ignored)} exceptions, expected {audits * len(IGNORED_VULNS)}")
    return findings


def test_the_audit_passes_over_exactly_the_cleared_advisories() -> None:
    assert ignore_findings(read_security_yml()) == []


def test_the_ignore_rule_fires() -> None:
    workflow = read_security_yml()
    smuggled = workflow.replace("--ignore-vuln CVE-2026-137940", "--ignore-vuln CVE-2026-137940 --ignore-vuln CVE-1", 1)
    assert ignore_findings(smuggled) == [
        "advisory CVE-1 is ignored but not cleared here",
        "2 audits carry 3 exceptions, expected 2",
    ]
    dropped = workflow.replace(" --ignore-vuln CVE-2026-137940", "", 1)
    assert ignore_findings(dropped) == ["2 audits carry 1 exceptions, expected 2"]


# -- the four measuring packages of phase 4 (plan 04-01, owner 18.12.2026) ------------------

# Distribution name -> (import name, cleared version). The owner cleared these
# four on 18.12.2026 as "Grenze bleibt, aeltere Pins": his first table named
# pypdf 7.3.1, rapidfuzz 3.14.7 and cryptography 51.0.1, all published in
# December and therefore younger than the cut-off below, so none of them was
# ever resolvable (measured before anything was locked, see 04-01-SUMMARY.md).
MEASURING_PACKAGES = {
    "pypdf": ("pypdf", "7.2.0"),
    "pdfminer.six": ("pdfminer", "20260107"),
    "rapidfuzz": ("rapidfuzz", "3.14.6"),
    "cryptography": ("cryptography", "50.0.2"),
}
# Owner rule 17.11.2026, held again on 18.12.2026: the cut-off is a fixed date,
# and moving it is a reviewed step of its own, never the side effect of a new
# pin. On 18.12.2026 moving it to 2026-12-09 would have carried 14 transitive
# packages along, uvicorn, uvloop, httpx, regex and phonenumbers among them.
# Moved on 22.12.2026 (owner approval) to close CVE-2026-145808 in transformers.
# Measured this time, not assumed: "uv lock" added kernels 0.19.1 and tomlkit
# 0.15.3 and moved transformers 5.22.1 to 5.27.0, and nothing else changed.
CUTOFF = "2026-12-08T00:00:00Z"
PRODUCT_SOURCE = BACKEND_ROOT / "src"
FORBIDDEN_IMPORTS = frozenset(import_name for import_name, _ in MEASURING_PACKAGES.values())


def canonical(name: str) -> str:
    """The PEP 503 form of a distribution name: pdfminer.six and pdfminer-six are one package."""
    return re.sub(r"[-_.]+", "-", name).lower()


def pinned(deps: list[str]) -> dict[str, list[str]]:
    """Canonical name -> every version the list pins it at."""
    pins: dict[str, list[str]] = {}
    for dep in deps:
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==(\S+)", dep)
        if match:
            pins.setdefault(canonical(match.group(1)), []).append(match.group(2))
    return pins


def dev_group(pyproject: dict) -> list[str]:
    return list(pyproject.get("dependency-groups", {}).get("dev", []))


def measuring_findings(pyproject: dict) -> list[str]:
    """Each of the four stands in the dev group at its cleared version and in no runtime dependency."""
    dev = pinned(dev_group(pyproject))
    runtime = pinned(dependencies(pyproject))
    findings = []
    for name, (_, version) in MEASURING_PACKAGES.items():
        found = dev.get(canonical(name), [])
        if found != [version]:
            findings.append(f"{name}: expected =={version} in the dev group, found {found}")
        if canonical(name) in runtime:
            findings.append(f"{name} is a runtime dependency")
    return findings


def locked_versions(lock: str, name: str) -> list[str]:
    """Every version uv.lock holds for one distribution."""
    found = []
    for block in lock.split("[[package]]")[1:]:
        entry = re.search(r'^name = "([^"]+)"\nversion = "([^"]+)"', block, re.MULTILINE)
        if entry is not None and canonical(entry.group(1)) == canonical(name):
            found.append(entry.group(2))
    return found


def imported_names(source: str) -> set[str]:
    """The top level module of every import of a file, both import forms.

    An AST walk, not a text search: a name in a docstring, a comment or a string
    is no import, and test_the_product_import_rule_fires holds that apart.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def product_import_findings(files: Iterable[Path]) -> list[str]:
    """Every product module that imports one of the four measuring packages."""
    findings = []
    for path in sorted(files):
        for name in sorted(imported_names(path.read_text(encoding="utf-8")) & FORBIDDEN_IMPORTS):
            findings.append(f"{path.name} imports {name}")
    return findings


def _product_files() -> list[Path]:
    files = sorted(PRODUCT_SOURCE.rglob("*.py"))
    # Positive control of the walk: the package really was found.
    assert len(files) > 10, len(files)
    return files


def test_the_measuring_packages_stand_in_the_dev_group_only() -> None:
    assert measuring_findings(read_pyproject()) == []


def test_the_dev_group_rule_fires() -> None:
    pyproject = read_pyproject()
    text = read_pyproject_text()
    # The version of the owner's first table, the one that is younger than the cut-off.
    wrong = tomllib.loads(text.replace('"pypdf==7.2.0"', '"pypdf==7.3.1"'))
    assert measuring_findings(wrong) == ["pypdf: expected ==7.2.0 in the dev group, found ['7.3.1']"]
    gone = tomllib.loads(text.replace('    "cryptography==50.0.2",\n', ""))
    assert measuring_findings(gone) == ["cryptography: expected ==50.0.2 in the dev group, found []"]
    # Slipped into the runtime, the way a careless move in phase 5 would leave it.
    moved = dict(pyproject)
    moved["project"] = dict(pyproject["project"])
    moved["project"]["dependencies"] = [*dependencies(pyproject), "rapidfuzz==3.14.6"]
    assert measuring_findings(moved) == ["rapidfuzz is a runtime dependency"]


def test_the_lock_holds_the_cleared_versions_under_the_standing_cut_off() -> None:
    pyproject, lock = read_pyproject(), read_lock()
    assert pyproject["tool"]["uv"]["exclude-newer"] == CUTOFF
    # The same gate as test_the_lock_holds_the_two_week_rule, named here as well:
    # these four pins were chosen so that the cut-off did not have to move.
    assert exclude_newer_findings(pyproject, lock) == []
    assert {name: locked_versions(lock, name) for name in MEASURING_PACKAGES} == {
        name: [version] for name, (_, version) in MEASURING_PACKAGES.items()
    }


def test_the_locked_version_rule_fires() -> None:
    lock = read_lock()
    assert locked_versions(lock, "pdfminer-six") == ["20260107"]
    assert locked_versions(lock, "pdfminer.six") == ["20260107"]
    assert locked_versions(lock, "there-is-no-such-package") == []


def test_no_product_module_imports_a_measuring_package() -> None:
    assert product_import_findings(_product_files()) == []


def test_the_product_import_rule_fires(tmp_path: Path) -> None:
    """Counter control: a real product module with two imports put in front of it."""
    sample = _product_files()[0]
    doctored = tmp_path / sample.name
    doctored.write_text(
        "import rapidfuzz\n"
        "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n" + sample.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    assert product_import_findings([doctored]) == [
        f"{sample.name} imports cryptography",
        f"{sample.name} imports rapidfuzz",
    ]
    # The same names in a docstring, a comment and a string are no import.
    innocent = tmp_path / "innocent.py"
    innocent.write_text(
        '"""rapidfuzz measures, pypdf checks."""\n# import pdfminer\nWHAT = "cryptography"\n', encoding="utf-8"
    )
    assert product_import_findings([innocent]) == []
