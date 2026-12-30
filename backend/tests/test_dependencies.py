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
- The four packages of the leak checker (pypdf, pdfminer.six, pypdfium2,
  rapidfuzz) stand in the runtime at the cleared versions and no longer in the
  dev group, and only leakcheck/ may import them (plan 05-02, D-05-08).
- cryptography stays a direct entry of the dev group only. It reaches the image
  through pdfminer.six (D-05-13), and no product module imports it or anything
  else that comes along the same way.
- uv.lock carries the checked sha256 of the pypdfium2 wheel for x86_64 and for
  aarch64: the wheel holds the prebuilt PDFium binary (D-05-04).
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
from importlib.metadata import packages_distributions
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


# -- the packages of the leak checker and the one measuring package (plans 04-01, 05-02) ----

# Distribution name -> (every top level package it brings, cleared version).
# The owner cleared pypdf, pdfminer.six and rapidfuzz on 18.12.2026 as "Grenze
# bleibt, aeltere Pins" (plan 04-01) and pypdfium2 on 30.12.2026 (D-05-08). They
# belong to leakcheck/ and to nothing else: a producer that used one of them
# would be checked by its own library.
CHECKER_PACKAGES = {
    "pypdf": (("pypdf",), "7.2.0"),
    "pdfminer.six": (("pdfminer",), "20260107"),
    "pypdfium2": (("pypdfium2", "pypdfium2_cfg", "pypdfium2_cli", "pypdfium2_raw"), "5.15.2"),
    "rapidfuzz": (("rapidfuzz",), "3.14.6"),
}
# Measures the product and is no part of it: the AESGCM seal of the holdout set.
MEASURING_PACKAGES = {"cryptography": (("cryptography",), "50.0.2")}
# What pdfminer.six pulls into the runtime (D-05-13). We name none of it.
PULLED_ALONG_IMPORTS = frozenset({"cryptography", "cffi", "_cffi_backend", "pycparser", "charset_normalizer"})
# The wheels of the image and their sha256, read from PyPI and recomputed over
# the downloaded files on 31.12.2026 (05-PACKAGES.md). Written out here, so a
# lock that carries another hash for the same version is red as well.
PDFIUM_WHEELS = {
    "x86_64": "dc31aea5b0fb9fefc9b537a65f4113980b2c40798445736a7e6565bc85161e37",
    "aarch64": "dd46e93c0c3a73f6cea8489baff6d77a5d0759dd53fbbce0aeb49c91830176fc",
}
# Owner rule 17.11.2026, held again on 18.12.2026: the cut-off is a fixed date,
# and moving it is a reviewed step of its own, never the side effect of a new
# pin. On 18.12.2026 moving it to 2026-12-09 would have carried 14 transitive
# packages along, uvicorn, uvloop, httpx, regex and phonenumbers among them.
# Moved on 22.12.2026 (owner approval) to close CVE-2026-145808 in transformers.
# Measured this time, not assumed: "uv lock" added kernels 0.19.1 and tomlkit
# 0.15.3 and moved transformers 5.22.1 to 5.27.0, and nothing else changed.
CUTOFF = "2026-12-08T00:00:00Z"
PRODUCT_PACKAGE = BACKEND_ROOT / "src" / "pii_redaction_backend"
CHECKER_FOLDER = "leakcheck"
CHECKER_IMPORTS = frozenset(name for names, _ in CHECKER_PACKAGES.values() for name in names)
FORBIDDEN_IMPORTS = PULLED_ALONG_IMPORTS | {name for names, _ in MEASURING_PACKAGES.values() for name in names}


def canonical(name: str) -> str:
    """The PEP 503 form of a distribution name: pdfminer.six and pdfminer-six are one package."""
    return re.sub(r"[-_.]+", "-", name).lower()


def requirements(deps: list[str], name: str) -> list[str]:
    """Every entry for one distribution, pinned or not, without its name: "==7.2.0"."""
    found = []
    for dep in deps:
        match = re.match(r"([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(.*)", dep)
        if match and canonical(match.group(1)) == canonical(name):
            found.append(match.group(2))
    return found


def dev_group(pyproject: dict) -> list[str]:
    return list(pyproject.get("dependency-groups", {}).get("dev", []))


def placement_findings(pyproject: dict) -> list[str]:
    """Each package stands once, at its cleared version, in the one list it belongs to."""
    runtime, dev = ("the runtime", dependencies(pyproject)), ("the dev group", dev_group(pyproject))
    findings = []
    for packages, (home, own), (elsewhere, other) in (
        (CHECKER_PACKAGES, runtime, dev),
        (MEASURING_PACKAGES, dev, runtime),
    ):
        for name, (_, version) in packages.items():
            found = requirements(own, name)
            if found != [f"=={version}"]:
                findings.append(f"{name}: expected =={version} in {home}, found {found}")
            if requirements(other, name):
                findings.append(f"{name} stands in {elsewhere}")
    return findings


def locked_packages(lock: str, name: str) -> list[dict]:
    """Every entry uv.lock holds for one distribution."""
    return [entry for entry in tomllib.loads(lock).get("package", []) if canonical(entry["name"]) == canonical(name)]


def locked_versions(lock: str, name: str) -> list[str]:
    return [entry["version"] for entry in locked_packages(lock, name)]


def locked_placement_findings(lock: str) -> list[str]:
    """The lock puts the packages into the same lists as pyproject.toml.

    The image and CI install with --frozen, which reads the lock alone: a moved
    pin without a new lock would leave the checker out of the image.
    """
    projects = locked_packages(lock, "pii_redaction_backend")
    if len(projects) != 1:
        return [f"expected the project once in uv.lock, found it {len(projects)} times"]
    runtime = {canonical(entry["name"]) for entry in projects[0].get("dependencies", [])}
    dev = {canonical(entry["name"]) for entry in projects[0].get("dev-dependencies", {}).get("dev", [])}
    findings = []
    for name in CHECKER_PACKAGES:
        if canonical(name) not in runtime:
            findings.append(f"{name} is locked outside the runtime")
        if canonical(name) in dev:
            findings.append(f"{name} is locked in the dev group")
    for name in MEASURING_PACKAGES:
        if canonical(name) not in dev:
            findings.append(f"{name} is locked outside the dev group")
        if canonical(name) in runtime:
            findings.append(f"{name} is locked in the runtime")
    return findings


def wheel_findings(lock: str) -> list[str]:
    """One glibc wheel of pypdfium2 per architecture, each with the checked sha256."""
    entries = locked_packages(lock, "pypdfium2")
    if len(entries) != 1:
        return [f"expected pypdfium2 once in uv.lock, found it {len(entries)} times"]
    findings = []
    for arch, digest in PDFIUM_WHEELS.items():
        wheels = [
            wheel
            for wheel in entries[0].get("wheels", [])
            if re.search(rf"-manylinux[^/]*_{arch}\.whl$", wheel.get("url", ""))
        ]
        if len(wheels) != 1:
            findings.append(f"pypdfium2 {arch}: expected one wheel, found {len(wheels)}")
            continue
        found = wheels[0].get("hash")
        if found != f"sha256:{digest}":
            findings.append(f"pypdfium2 {arch}: expected the checked sha256, found {found}")
    return findings


def imported_names(source: str) -> set[str]:
    """The top level module of every import of a file, by statement or by a call with a fixed name.

    An AST walk, not a text search: a name in a docstring, a comment or a string
    is no import, and test_the_product_import_rule_fires holds that apart.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call):
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
            if called in {"import_module", "__import__"}:
                for value in [*node.args[:1], *(word.value for word in node.keywords if word.arg == "name")]:
                    if isinstance(value, ast.Constant) and isinstance(value.value, str):
                        found.add(value.value.split(".")[0])
    return found


def product_import_findings(files: Iterable[Path], package: Path) -> list[str]:
    """Every product module that imports a package it may not name.

    The packages of the checker belong to leakcheck/ directly below the product
    package, what pdfminer.six pulls along belongs to nobody.
    """
    findings = []
    for path in sorted(files):
        place = path.relative_to(package)
        forbidden = FORBIDDEN_IMPORTS if place.parts[0] == CHECKER_FOLDER else FORBIDDEN_IMPORTS | CHECKER_IMPORTS
        for name in sorted(imported_names(path.read_text(encoding="utf-8")) & forbidden):
            findings.append(f"{place.as_posix()} imports {name}")
    return findings


def _product_files() -> list[Path]:
    files = sorted(PRODUCT_PACKAGE.rglob("*.py"))
    # Positive control of the walk: the package and the checker's folder really were found.
    assert len(files) > 10, len(files)
    assert any(path.relative_to(PRODUCT_PACKAGE).parts[0] == CHECKER_FOLDER for path in files)
    return files


def test_the_checker_packages_stand_in_the_runtime_and_cryptography_in_the_dev_group() -> None:
    assert placement_findings(read_pyproject()) == []


def test_the_placement_rule_fires() -> None:
    pyproject = read_pyproject()

    def doctored(runtime: list[str], dev: list[str]) -> dict:
        return {"project": {"dependencies": runtime}, "dependency-groups": {"dev": dev}}

    runtime, dev = dependencies(pyproject), dev_group(pyproject)
    # The version of the owner's first table, the one that is younger than the cut-off.
    wrong = [dep.replace("pypdf==7.2.0", "pypdf==7.3.1") for dep in runtime]
    assert placement_findings(doctored(wrong, dev)) == ["pypdf: expected ==7.2.0 in the runtime, found ['==7.3.1']"]
    gone = [dep for dep in runtime if not dep.startswith("pypdfium2")]
    assert placement_findings(doctored(gone, dev)) == ["pypdfium2: expected ==5.15.2 in the runtime, found []"]
    twice = [*runtime, "PyPDFium2==5.15.2"]
    assert placement_findings(doctored(twice, dev)) == [
        "pypdfium2: expected ==5.15.2 in the runtime, found ['==5.15.2', '==5.15.2']"
    ]
    # A second entry left behind in dev, once pinned and once as an open range.
    for left in ("pdfminer.six==20260107", "pdfminer-six>=20250101"):
        assert placement_findings(doctored(runtime, [*dev, left])) == ["pdfminer.six stands in the dev group"]
    sealed = [dep for dep in dev if not dep.startswith("cryptography")]
    assert placement_findings(doctored(runtime, sealed)) == [
        "cryptography: expected ==50.0.2 in the dev group, found []"
    ]
    assert placement_findings(doctored([*runtime, "cryptography==50.0.2"], dev)) == [
        "cryptography stands in the runtime"
    ]


def test_the_lock_holds_the_cleared_versions_under_the_standing_cut_off() -> None:
    pyproject, lock = read_pyproject(), read_lock()
    assert pyproject["tool"]["uv"]["exclude-newer"] == CUTOFF
    # The same gate as test_the_lock_holds_the_two_week_rule, named here as well:
    # these pins were chosen so that the cut-off did not have to move.
    assert exclude_newer_findings(pyproject, lock) == []
    packages = CHECKER_PACKAGES | MEASURING_PACKAGES
    assert {name: locked_versions(lock, name) for name in packages} == {
        name: [version] for name, (_, version) in packages.items()
    }


def test_the_locked_version_rule_fires() -> None:
    lock = read_lock()
    assert locked_versions(lock, "pdfminer-six") == ["20260107"]
    assert locked_versions(lock, "pdfminer.six") == ["20260107"]
    assert locked_versions(lock, "there-is-no-such-package") == []


def test_the_lock_places_the_packages_like_pyproject() -> None:
    assert locked_placement_findings(read_lock()) == []


def test_the_locked_placement_rule_fires() -> None:
    def lock(runtime: list[str], dev: list[str]) -> str:
        def table(names: list[str]) -> str:
            return ", ".join(f'{{ name = "{name}" }}' for name in names)

        return (
            f'[[package]]\nname = "pii-redaction-backend"\nversion = "0.1.0"\ndependencies = [{table(runtime)}]\n'
            f"\n[package.dev-dependencies]\ndev = [{table(dev)}]\n"
        )

    checker = ["pypdf", "pdfminer-six", "pypdfium2", "rapidfuzz"]
    assert locked_placement_findings(lock(checker, ["cryptography"])) == []
    # The state before plan 05-02, with a pyproject.toml that had already moved.
    stale = locked_placement_findings(lock(["pypdf", "pypdfium2"], ["pdfminer-six", "rapidfuzz", "cryptography"]))
    assert stale == [
        "pdfminer.six is locked outside the runtime",
        "pdfminer.six is locked in the dev group",
        "rapidfuzz is locked outside the runtime",
        "rapidfuzz is locked in the dev group",
    ]
    assert locked_placement_findings(lock([*checker, "cryptography"], [])) == [
        "cryptography is locked outside the dev group",
        "cryptography is locked in the runtime",
    ]
    assert locked_placement_findings("version = 1\n") == ["expected the project once in uv.lock, found it 0 times"]


def test_the_lock_carries_the_checked_hash_of_every_pdfium_wheel() -> None:
    assert wheel_findings(read_lock()) == []


def test_the_wheel_rule_fires() -> None:
    def lock(x86_64: str, aarch64: str) -> str:
        base = "https://files.pythonhosted.org/packages/pypdfium2-5.15.2-py3-none"
        return (
            '[[package]]\nname = "pypdfium2"\nversion = "5.15.2"\nwheels = [\n'
            f'    {{ url = "{base}-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"{x86_64} }},\n'
            f'    {{ url = "{base}-manylinux_2_17_aarch64.manylinux2014_aarch64.whl"{aarch64} }},\n'
            f'    {{ url = "{base}-musllinux_1_2_x86_64.whl", hash = "sha256:{"0" * 64}" }},\n]\n'
        )

    good = {arch: f', hash = "sha256:{digest}"' for arch, digest in PDFIUM_WHEELS.items()}
    assert wheel_findings(lock(good["x86_64"], good["aarch64"])) == []
    assert wheel_findings(lock("", good["aarch64"])) == ["pypdfium2 x86_64: expected the checked sha256, found None"]
    assert wheel_findings(lock(good["x86_64"], "")) == ["pypdfium2 aarch64: expected the checked sha256, found None"]
    # Another file under the same version, and a hash of another kind.
    swapped = f"sha256:{'a' * 64}"
    assert wheel_findings(lock(good["x86_64"], f', hash = "{swapped}"')) == [
        f"pypdfium2 aarch64: expected the checked sha256, found {swapped}"
    ]
    weak = f"md5:{'a' * 32}"
    assert wheel_findings(lock(f', hash = "{weak}"', good["aarch64"])) == [
        f"pypdfium2 x86_64: expected the checked sha256, found {weak}"
    ]
    # One architecture missing: the musl wheel of the same machine does not stand in for it.
    missing = lock(good["x86_64"], good["aarch64"]).replace("manylinux_2_17_x86_64.manylinux2014_x86_64", "win_amd64")
    assert wheel_findings(missing) == ["pypdfium2 x86_64: expected one wheel, found 0"]
    assert wheel_findings("version = 1\n") == ["expected pypdfium2 once in uv.lock, found it 0 times"]


def test_the_import_rule_knows_every_top_level_package_of_the_checker() -> None:
    """Read from what is installed: a wheel can bring more packages than its name says."""
    installed: dict[str, set[str]] = {}
    for module, owners in packages_distributions().items():
        for owner in owners:
            installed.setdefault(canonical(owner), set()).add(module)
    known = {name: set(names) for name, (names, _) in (CHECKER_PACKAGES | MEASURING_PACKAGES).items()}
    assert {name: installed.get(canonical(name), set()) for name in known} == known
    for name in ("cffi", "pycparser", "charset-normalizer"):
        brought = {module for module in installed[name] if "__mypyc" not in module}
        assert brought, name
        assert brought <= FORBIDDEN_IMPORTS


def test_no_product_module_imports_a_package_it_may_not_name() -> None:
    assert product_import_findings(_product_files(), PRODUCT_PACKAGE) == []


def test_the_product_import_rule_fires(tmp_path: Path) -> None:
    """Counter control: the same source below leakcheck/ and beside it."""

    def put(place: str, source: str) -> Path:
        path = tmp_path / place
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        return path

    checker = (
        "import pypdf\nimport pypdfium2_raw\nfrom pdfminer.high_level import extract_pages\n"
        "def later():\n    from rapidfuzz import fuzz\n"
    )
    inside = put("leakcheck/children/reader.py", checker)
    assert product_import_findings([inside], tmp_path) == []
    # Beside it, and in a folder that only carries the same name further down.
    for place in ("index/reader.py", "index/leakcheck/reader.py", "leakcheck.py"):
        assert product_import_findings([put(place, checker)], tmp_path) == [
            f"{place} imports pdfminer",
            f"{place} imports pypdf",
            f"{place} imports pypdfium2_raw",
            f"{place} imports rapidfuzz",
        ]
    # cryptography and its company are nobody's, not even the checker's.
    pulled = "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\nimport cffi, charset_normalizer\n"
    for place in ("leakcheck/seal.py", "index/seal.py"):
        assert product_import_findings([put(place, pulled)], tmp_path) == [
            f"{place} imports cffi",
            f"{place} imports charset_normalizer",
            f"{place} imports cryptography",
        ]
    # A fixed name handed to importlib is an import as well.
    calls = 'import importlib\nimportlib.import_module("pypdfium2.raw")\n__import__(name="rapidfuzz")\n'
    assert product_import_findings([put("runner/calls.py", calls)], tmp_path) == [
        "runner/calls.py imports pypdfium2",
        "runner/calls.py imports rapidfuzz",
    ]
    # A real product module with one import put in front of it.
    sample = next(path for path in _product_files() if path.name == "runner.py")
    doctored = put("runner/runner.py", "import rapidfuzz\n" + sample.read_text(encoding="utf-8"))
    assert product_import_findings([doctored], tmp_path) == ["runner/runner.py imports rapidfuzz"]
    # The same names in a docstring, a comment and a string are no import.
    innocent = put(
        "index/innocent.py", '"""rapidfuzz measures, pypdf checks."""\n# import pdfminer\nWHAT = "cryptography"\n'
    )
    assert product_import_findings([innocent], tmp_path) == []
