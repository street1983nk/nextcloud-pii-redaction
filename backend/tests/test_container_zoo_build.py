"""Stage A of the leak zoo is built new in every run and proves itself there (plan 04-10).

Two halves, and the first is the reason for the second:

    the rules over the builder   ci/zoo/build_ci.py against ci/zoo/classes.json:
                                 every class the table gives to plan 04-10 has a
                                 recipe, the normalisation lock refuses a
                                 revision class before anything is built, the
                                 committed manifest fragment is the one the
                                 builder writes, and no canary value stands in
                                 the builder or in a line it prints (T-04-04).
                                 These run on every local test run.
    the proof in the container   the files of the run under PII_ZOO: each one is
                                 there, each one passes the class proof of
                                 ci/zoo/proof.py at the file that was just
                                 built (recipe fidelity, T-04-27), and the
                                 channels of every class find nothing in the
                                 counterpart of the same build. The measurement
                                 lines name the two tools that decided the
                                 result.

The workflow rules of this plan are held here and not in tests/test_workflows.py,
because that file belongs to the plans of phase 2; the shape of the rules is the
one of index_fixture_problems() there, self tests included.
"""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import CI_ROOT, REPO_ROOT, record_measurement
from tests.test_container_ar_risks import _say, measure_line
from tests.test_zoo_class_proof import (
    STAGE_A_AUDIT,
    ZOO_ENV,
    delivered,
    flate_object,
    in_the_image,
    plain_object,
    shown,
    two_revisions,
)
from tests.zoo_markers import classes, fingerprint

# ci/ through the place sandbox.yml names; in the image there is no repository
# root to hang it on (see CI_ROOT in tests/conftest.py).
BUILDER = CI_ROOT / "zoo" / "build_ci.py"
ZOO = CI_ROOT / "zoo"
FRAGMENT = ZOO / "manifest.stage_a.json"
RECIPE = ZOO / "recipes" / "stage_a.md"
REPORT = "zoo-build.json"
TOOL_VERSIONS = Path("/app/tool-versions.txt")
PLAN = "04-10"
GAP = "L-04"
DASH = "-"


def builder() -> ModuleType:
    """ci/zoo/build_ci.py as a module; it finds proof.py beside itself."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("ci_zoo_build", BUILDER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table() -> dict[str, Any]:
    """The class table as the builder reads it."""
    return builder().table_of(ZOO / "classes.json")


# The fifteen keys this plan builds, as a constant and not as a read of the class table: a
# container test must not be parametrised from a repository file, because the collection of the
# container run has to select exactly the same cases without ci/ in the image
# (tests/test_collection_reads_no_files.py, plan 02-12). The constant is held against the table
# by test_every_class_the_table_gives_to_this_plan_has_a_recipe below, so it cannot drift.
STAGE_A_KEYS: Final = (
    "neutral_docx",
    "neutral_odt",
    "neutral_pdf",
    "odt_conditional_text",
    "odt_meta_thumbnail",
    "pdf_actualtext",
    "pdf_catalog_dests",
    "pdf_overlay",
    "pdf_page_labels",
    "pdf_rare_glyphs",
    "pdf_shared_header_xobject",
    "pdf_struct_encrypted",
    "pdf_struct_linear",
    "pdf_struct_objstm",
    "pdf_struct_plain",
)


def plan_keys() -> list[str]:
    """Every key the class table gives to this plan; read when a test runs, never at import."""
    return sorted(key for key, entry in classes().items() if entry["plan"] == PLAN)


# -- the rules over the builder ---------------------------------------------------------------


def test_every_class_the_table_gives_to_this_plan_has_a_recipe() -> None:
    module = builder()
    recipes = sorted(set(module.RECIPES) | set(module.VARIANTS) | set(module.LABELS))

    assert recipes == plan_keys()
    assert list(STAGE_A_KEYS) == plan_keys()
    assert module.keys_of(table()) == plan_keys()
    # Nothing of another plan and nothing of stage B slips in.
    assert all(classes()[key]["stage"] == "A" for key in recipes)


def test_the_preflight_names_a_class_the_table_added_to_this_plan(tmp_path: Path) -> None:
    """Positive control of the rule above: a table with one more entry of this plan refuses."""
    module = builder()
    content = json.loads((ZOO / "classes.json").read_text(encoding="utf-8"))
    for item in content["entries"]:
        if item["key"] == "pdf_structtree":
            item["plan"] = PLAN
    path = tmp_path / "classes.json"
    path.write_text(json.dumps(content), encoding="utf-8")

    with pytest.raises(module.Refused) as refusal:
        module.preflight(module.table_of(path))

    assert "pdf_structtree" in str(refusal.value)


def test_the_normalisation_lock_refuses_every_revision_class() -> None:
    """T-04-28: qpdf writes a file completely new, so a class made of a revision never reaches it."""
    module = builder()
    locked = sorted(key for key, entry in classes().items() if entry["normalise"] is not True)
    refused = []
    for key in locked:
        with pytest.raises(module.Refused) as refusal:
            module.guard_normalise(classes()[key])
        refused.append(key)
        assert key in str(refusal.value)
    # Positive control: a class the table allows to be normalised passes the same lock.
    module.guard_normalise(classes()["pdf_struct_plain"])

    assert refused == locked
    assert locked == ["pdf_acrobat_incremental", "pdf_incremental", "pdf_signature"]


def test_the_builder_ends_with_two_and_builds_nothing_when_a_variant_is_locked(tmp_path: Path) -> None:
    """The lock stands in the preflight, so it is reached before the first file exists."""
    module = builder()
    content = json.loads((ZOO / "classes.json").read_text(encoding="utf-8"))
    for item in content["entries"]:
        if item["key"] == "pdf_struct_objstm":
            item["normalise"] = False
    path = tmp_path / "classes.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    out = tmp_path / "zoo"

    def never(argv: list[str], timeout_s: float) -> str:  # the point is that it is never called
        raise AssertionError("the builder ran a tool although the lock had to refuse first")

    code = module.main(["--table", str(path), str(out)], never)

    assert code == 2
    assert not out.exists()


def test_the_committed_fragment_is_the_one_the_builder_writes() -> None:
    """The fragment is written by hand once, because the files of stage A are not in the tree."""
    module = builder()

    assert json.loads(FRAGMENT.read_text(encoding="utf-8")) == module.fragment(table())


def test_the_fragment_carries_every_entry_of_this_plan_without_a_hash() -> None:
    content = json.loads(FRAGMENT.read_text(encoding="utf-8"))
    entries = {record["key"]: record for record in content["entries"]}

    held_open = sorted(key for key in builder().open_findings() if key in plan_keys())

    # A class of the list of named open findings is built in every run and carries no entry.
    assert sorted(entries) == [key for key in plan_keys() if key not in held_open]
    assert [key for key in held_open if key in entries] == []
    assert all(record["rebuilt_each_run"] is True for record in entries.values())
    assert all(record["sha256"] is None and record["bytes"] is None for record in entries.values())
    assert all(record["file"] == f"files/{key}.{classes()[key]['format']}" for key, record in entries.items())
    assert all(record["personal_data"].startswith("none") for record in entries.values())


def test_the_recipe_describes_every_class_of_this_plan() -> None:
    """A human has to be able to rebuild a class by hand: every key stands in the recipe."""
    text = RECIPE.read_text(encoding="utf-8")

    missing = [key for key in plan_keys() if key not in text]
    # Positive control: a key that does not exist is not in the recipe either.
    absent = "pdf_struct_sideways" in text

    assert missing == []
    assert not absent
    assert "qpdf" in text
    assert "LibreOffice" in text


def test_no_canary_value_stands_in_the_builder_or_in_a_line_it_prints() -> None:
    """T-04-04: the builder reads every marker out of the table and never carries one itself."""
    module = builder()
    source = BUILDER.read_text(encoding="utf-8")
    values = [value for entry in classes().values() for value in entry["markers"].values()]
    record = {
        "file": "files/pdf_actualtext.pdf",
        "bytes": 1,
        "ms": 1,
        "found": ["actual_text"],
        "where": {"actual_text": "pdf_text_two:pypdf"},
        "flags": [],
        "result": "ok",
    }
    line = module.line_of("pdf_actualtext", record)

    assert [value for value in values if value in source] == []
    assert [value for value in values if value in line] == []
    # Positive control of the search: the table itself carries every one of them.
    assert [value for value in values if value in (ZOO / "classes.json").read_text(encoding="utf-8")] == values
    assert "key=pdf_actualtext" in line
    assert line.endswith(" open=-")


# -- the verdict of the builder, channel by channel -------------------------------------------------

# A sentinel, no marker of the table, and an entry made for these cases alone: the verdict of
# the builder is a rule over channels, so it is held here on byte images and not on a class.
VERDICT_SENTINEL = "ZOOBUILDVERDICTSENTINEL"
VERDICT_ENTRY: Final[dict[str, Any]] = {
    "key": "pdf_verdict_case",
    "tool": "Adobe Acrobat",
    "markers": {"sentinel": VERDICT_SENTINEL},
    "proof": [
        {"kind": "pdf_revisions", "revision": "second", "slots": ["sentinel"]},
        {"kind": "pdf_raw_stream", "slots": ["sentinel"]},
    ],
}
NAMED: Final = {"pdf_verdict_case": {"channel": "pdf_revisions:second", "slots": ["sentinel"]}}


def in_the_first_revision_only() -> bytes:
    """The raw stream pass finds the sentinel, the appended part does not carry it."""
    return two_revisions(plain_object(1, VERDICT_SENTINEL.encode()), plain_object(2, b"Endfassung"))


def in_both_revisions() -> bytes:
    return two_revisions(flate_object(1, shown(VERDICT_SENTINEL)), plain_object(2, VERDICT_SENTINEL.encode()))


def test_the_builder_refuses_a_class_one_channel_of_which_stays_mute() -> None:
    """Every channel has to find every slot it names: a second channel that finds it is no excuse."""
    module = builder()

    with pytest.raises(module.Refused) as refusal:
        module.prove(VERDICT_ENTRY, in_the_first_revision_only(), {})
    proved = module.prove(VERDICT_ENTRY, in_both_revisions(), {})

    assert "pdf_revisions:second" in str(refusal.value)
    assert "do not find slots they name" in str(refusal.value)
    assert VERDICT_SENTINEL not in str(refusal.value)
    # Positive control: the same entry on a file that keeps both channels is proved, and not open.
    assert proved["found"] == ["sentinel"]
    assert "open" not in proved


def test_the_builder_holds_a_named_open_finding_against_the_file_of_the_run() -> None:
    """Open is a measured state: the named channel misses the named slots, and nothing else is wrong."""
    module = builder()

    held = module.prove(VERDICT_ENTRY, in_the_first_revision_only(), NAMED)
    with pytest.raises(module.Refused) as gone:
        module.prove(VERDICT_ENTRY, in_both_revisions(), NAMED)
    with pytest.raises(module.Refused) as other:
        module.prove(
            VERDICT_ENTRY,
            in_the_first_revision_only(),
            {"pdf_verdict_case": {"channel": "pdf_raw_stream", "slots": ["sentinel"]}},
        )
    with pytest.raises(module.Refused) as nowhere:
        module.prove(VERDICT_ENTRY, two_revisions(plain_object(1, b"leer"), plain_object(2, b"leer")), NAMED)

    assert held["open"] == {"pdf_revisions:second": ["sentinel"]}
    assert held["found"] == ["sentinel"]
    assert "open=pdf_revisions:second:sentinel" in module.line_of("pdf_verdict_case", {**held, "result": "ok"})
    assert "no longer holds" in str(gone.value)
    assert "the list of open findings names" in str(other.value)
    assert "did not find the slots ['sentinel']" in str(nowhere.value)


def test_the_open_findings_of_this_plan_are_classes_it_builds_and_the_fragment_leaves_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real list, which may name no class of this plan, and a forged one that does."""
    module = builder()

    def problems() -> tuple[list[str], list[str]]:
        named = {key: item for key, item in module.open_findings().items() if key in plan_keys()}
        written = {record["key"] for record in module.fragment(table())["entries"]}
        labels = {key: [in_the_table_label(channel) for channel in classes()[key]["proof"]] for key in named}
        wrong = [key for key in named if key not in set(module.RECIPES) | set(module.VARIANTS) | set(module.LABELS)]
        wrong += [key for key in named if key in written]
        wrong += [key for key, item in named.items() if item["channel"] not in labels[key]]
        return wrong, sorted(set(plan_keys()) - written)

    real = problems()
    forged = {"key": "pdf_overlay", "channel": "pdf_raw_stream", "slots": ["covered_text"]}
    (tmp_path / "forged.json").write_text(json.dumps({"entries": [forged]}), encoding="utf-8", newline="\n")
    monkeypatch.setattr(module, "FINDINGS", str(tmp_path / "forged.json"))
    held = problems()

    assert real[0] == []
    # Since quick 261223-gzr no class of this plan is open: the fragment leaves none out.
    assert real[1] == []
    assert held == ([], ["pdf_overlay"])
    assert module.open_findings(ZOO / "no-such-list.json") == {}


def in_the_table_label(channel: dict[str, Any]) -> str:
    """The label of a channel as ci/zoo/proof.py spells it, through the builder's own channel module."""
    return str(builder().channels().channel_label(channel))


def test_no_canary_value_reaches_the_options_the_report_writes() -> None:
    """T-04-04, second half: the gate above reads the source and the printed line, and a value
    that travels only through the written record passes both. Z03 is the one class of stage A
    whose qpdf option CARRIES the marker, so that record is where it would leak.
    """
    module = builder()
    value = str(classes()["pdf_page_labels"]["markers"]["page_label"])
    options = module.label_options(value)

    written = json.dumps(module.masked_options(options, value))

    assert value not in written
    assert module.PREFIX_MASK in written
    # Positive control of the search: unmasked, the same options carry the value twice, so the
    # check above would fail on the old record and this one is not vacuous.
    assert sum(value in part for part in options) == 2
    # The shape has to survive the masking, otherwise the report loses what it is for.
    assert written.count(module.PREFIX_MASK) == 2
    assert "--set-page-labels" in written


def test_the_gate_of_the_catalog_destinations_counts_the_declared_form_alone(tmp_path: Path) -> None:
    """The measure of Z21: only a marker in the DECLARED catalog /Dests dictionary passes.

    A file that carries the very marker in the /Names tree instead is refused: a hit of
    the joined target names_dests could come from either form, and this class claims the
    catalog one (the pattern of the prefix gate of Z03). The refusal carries numbers and
    never a name (T-04-04).
    """
    from tests import test_zoo_class_proof as proofs

    module = builder()
    make = proofs.builder()
    value = str(classes()["pdf_catalog_dests"]["markers"]["catalog_dest"])
    page = make.HEAD + make._text(72, 600, "Abschnitt")
    catalog_pdf = make._page_pdf(
        page, catalog=b"/Dests 6 0 R ", extra=(b"<< /" + value.encode() + b" [3 0 R /XYZ 0 800 0] >>",)
    )
    tree_pdf = make._page_pdf(
        page,
        catalog=b"/Names << /Dests 6 0 R >> ",
        extra=(b"<< /Names [(" + value.encode() + b") [3 0 R /XYZ 0 800 0]] >>",),
    )
    markers = {"catalog_dest": value}

    sound = module.measure_catalog_dests(module.Built("pdf_catalog_dests", tmp_path, catalog_pdf, None, markers))
    with pytest.raises(module.Refused) as tree_only:
        module.measure_catalog_dests(module.Built("pdf_catalog_dests", tmp_path, tree_pdf, None, markers))
    with pytest.raises(module.Refused):
        module.measure_catalog_dests(module.Built("pdf_catalog_dests", tmp_path, make._page_pdf(page), None, markers))

    assert sound == {"catalog_dests": 1, "declared_catalog_hits": 1, "name_tree_dests": 0}
    assert "1 tree names" in str(tree_only.value)
    assert value not in str(tree_only.value)


def test_the_builder_imports_no_pdf_writer_of_its_own() -> None:
    """Every file comes out of a foreign tool; the builder has no writer and no renderer."""
    module = builder()
    source = BUILDER.read_text(encoding="utf-8")
    names = {
        node.module.split(".")[0] if isinstance(node, ast.ImportFrom) and node.module else ""
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
    } | {
        alias.name.split(".")[0]
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Import)
        for alias in node.names
    }

    assert "pymupdf" not in names
    assert "fitz" not in names
    assert "pikepdf" not in names
    assert "reportlab" not in names
    # The one module of its own it may use is the channel module beside it, and it is loaded
    # from that file and never over sys.path, so the import gate above stays a plain search.
    assert module.PROOF == "proof.py"
    assert (ZOO / module.PROOF).is_file()
    assert "probe(" in source


# -- the rules over sandbox.yml ------------------------------------------------------------------

SANDBOX = REPO_ROOT / ".github" / "workflows" / "sandbox.yml"
ZOO_STEP = "      - name: Build the leak zoo, stage A"
# The step that builds the one class of stage A build_ci.py leaves out, the MRC substitute of
# plan 04-14. Its own rules stand in tests/test_container_zoo_mrc.py; the name stands here,
# because the rule over the files of the audit below needs every step that writes one.
MRC_STEP = "      - name: Build the leak zoo, the MRC substitute"
ZOO_STEPS: Final = (ZOO_STEP, MRC_STEP)
SERVER_STEP = "      - name: Start the server as PID 1 without a network"
ZOO_RUN = "pii-sandbox:test -I /ci/zoo/build_ci.py /out"
ZOO_CI_MOUNT = '-v "${GITHUB_WORKSPACE}/ci:/ci:ro"'
ZOO_MOUNT = '-v "${PII_ZOO}:/zoo:ro"'
ZOO_ENV_LINE = "-e PII_ZOO=/zoo"
# sbx runs the container tests, and they read the class table and the channel
# module out of ci/: the folder is mounted there too and the place is named, so
# no reader has to guess a path (run 50454766629, 19 cases on /ci/zoo/classes.json).
CI_ENV_LINE = "-e PII_CI=/ci"


def zoo_step_problems(source: str) -> list[str]:
    """The zoo of stage A: built in the test image before the server starts, mounted read only."""
    found: list[str] = []
    if ZOO_STEP not in source:
        return ["no step builds the leak zoo"]
    step = source.partition(ZOO_STEP)[2].partition("\n      - name: ")[0]
    if ZOO_RUN not in step:
        found.append("the step does not run build_ci.py in the test image")
    if ZOO_CI_MOUNT not in step:
        found.append("ci/ is not mounted read only into the build run")
    if "--network none" not in step:
        found.append("the build run has a network")
    if "--user 10001:10001" not in step:
        found.append("the build run is not the user of the server")
    if "check_manifest.py" not in step:
        found.append("the step does not hold the built files against the manifest fragment")
    if source.index(ZOO_STEP) > source.index(SERVER_STEP):
        found.append("the zoo is built after the server started")
    server = source.partition(SERVER_STEP)[2].partition("\n      - name: ")[0]
    if ZOO_MOUNT not in server:
        found.append("sbx does not mount the zoo read only")
    if ZOO_CI_MOUNT not in server:
        found.append("sbx does not mount ci/ read only")
    runs = [line for line in source.splitlines() if "docker exec" in line and line.rstrip().endswith("/app/tests")]
    if not runs or any(ZOO_ENV_LINE not in line for line in runs):
        found.append("the container run does not name PII_ZOO")
    if not runs or any(CI_ENV_LINE not in line for line in runs):
        found.append("the container run does not name PII_CI")
    return found


def test_the_zoo_is_built_and_mounted() -> None:
    assert zoo_step_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_zoo_rules_fire_without_the_step() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    head, _, rest = source.partition(ZOO_STEP)
    without = head + "      - name: " + rest.partition("\n      - name: ")[2]

    assert ZOO_STEP not in without
    assert zoo_step_problems(without) == ["no step builds the leak zoo"]


def test_self_the_zoo_rules_fire_on_each_part() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    head, step, rest = source.partition(ZOO_STEP)
    body, separator, tail = rest.partition("\n      - name: ")

    server_head, server_step, server_rest = source.partition(SERVER_STEP)
    server_body, server_separator, server_tail = server_rest.partition("\n      - name: ")

    # The same string stands in the build step and in the server step now, so this
    # mutation hits both and the expectation carries both complaints.
    writable = source.replace(ZOO_CI_MOUNT, '-v "${GITHUB_WORKSPACE}/ci:/ci"')
    server_writable = (
        server_head
        + server_step
        + server_body.replace(ZOO_CI_MOUNT, '-v "${GITHUB_WORKSPACE}/ci:/ci"')
        + server_separator
        + server_tail
    )
    unmounted = source.replace(ZOO_MOUNT, "")
    unnamed = source.replace(ZOO_ENV_LINE + " ", "")
    unnamed_ci = source.replace(CI_ENV_LINE + " ", "")
    networked = head + step + body.replace("--network none", "--network bridge") + separator + tail
    rooted = head + step + body.replace("--user 10001:10001", "--user 0:0") + separator + tail
    unchecked = head + step + body.replace("check_manifest.py", "cat") + separator + tail

    assert zoo_step_problems(writable) == [
        "ci/ is not mounted read only into the build run",
        "sbx does not mount ci/ read only",
    ]
    assert zoo_step_problems(server_writable) == ["sbx does not mount ci/ read only"]
    assert zoo_step_problems(unmounted) == ["sbx does not mount the zoo read only"]
    assert zoo_step_problems(unnamed) == ["the container run does not name PII_ZOO"]
    assert zoo_step_problems(unnamed_ci) == ["the container run does not name PII_CI"]
    assert zoo_step_problems(networked) == ["the build run has a network"]
    assert zoo_step_problems(rooted) == ["the build run is not the user of the server"]
    assert zoo_step_problems(unchecked) == ["the step does not hold the built files against the manifest fragment"]


# The classes of stage A whose file no step of sandbox.yml builds. The channel audit asks for
# the file of every class of stage A in the zoo of the run, and a missing one is a failure
# there and never a skip (tests/test_zoo_class_proof.py, file_of_this_run). Until 22.12.2026
# this list named the MRC substitute: ci/zoo/build_mrc.py was run by no workflow, and the four
# cases of that class would have been red in the container run. The step MRC_STEP builds it
# since, so the list is empty, as its first comment promised for that day. It stays as a name:
# it is the measured list of what the steps leave out, and a class of stage A that the table
# gains without a step that builds it has to be written down here before the test below is
# green again, which is a sentence somebody has to answer for.
NO_STEP_BUILDS: Final[tuple[str, ...]] = ()
# The one key of stage A that plan 04-14 builds and plan 04-10 does not.
MRC_KEY: Final = "pdf_mrc_substitute"


def step_of(source: str, name: str) -> str:
    """One step of the workflow, from behind its name to the next one."""
    return source.partition(name)[2].partition("\n      - name: ")[0]


def code_of(step: str) -> str:
    """A step without its comment lines: no rule may be satisfied by a sentence about it.

    The comment that stands above a step belongs to the text of the step before it, so a
    rule that read comments too would find the file names of the next step in this one.
    """
    return "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))


def without_step(source: str, name: str) -> str:
    """The workflow without one whole step, the way the self tests of this file cut one out."""
    head, _, rest = source.partition(name)
    return head + "      - name: " + rest.partition("\n      - name: ")[2]


def unbuilt_stage_a(source: str) -> list[str]:
    """The classes of stage A whose file no building step names, so no run can carry it."""
    steps = "\n".join(code_of(step_of(source, name)) for name in ZOO_STEPS if name in source)
    return sorted(
        key for key, entry in classes().items() if entry["stage"] == "A" and f"{key}.{entry['format']}" not in steps
    )


def test_the_zoo_step_builds_every_file_the_container_audit_asks_for_but_the_named_one() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    audited = sorted({key for key, _, _ in STAGE_A_AUDIT})

    unbuilt = unbuilt_stage_a(source)
    # Positive controls: a step that lost one name reports that class, a run without the step
    # of plan 04-14 reports the class that step builds, and a sentence about a file builds none.
    thinner = unbuilt_stage_a(source.replace("pdf_overlay.pdf ", ""))
    without = unbuilt_stage_a(without_step(source, MRC_STEP))
    sentence = ZOO_STEP + "\n        # pdf_mrc_substitute.pdf is built by a later step"
    talked = unbuilt_stage_a(without_step(source, MRC_STEP).replace(ZOO_STEP, sentence, 1))

    assert [name for name in ZOO_STEPS if name not in source] == []
    assert unbuilt == list(NO_STEP_BUILDS)
    assert unbuilt == []
    assert [key for key in audited if key not in NO_STEP_BUILDS and key != MRC_KEY] == list(STAGE_A_KEYS)
    assert MRC_KEY in audited
    assert thinner == ["pdf_overlay"]
    assert without == [MRC_KEY]
    assert talked == [MRC_KEY]


# -- the proof in the container ---------------------------------------------------------------------


def zoo_root() -> Path:
    """Where the files of this run stand; without PII_ZOO the container step did not run."""
    named = os.environ.get(ZOO_ENV)
    if not named:
        pytest.fail(f"{ZOO_ENV} is not set: sandbox.yml has to build the zoo before the container tests (plan 04-10)")
    return Path(named)


def report() -> dict[str, Any]:
    """What the build run wrote down beside the files."""
    path = zoo_root() / REPORT
    if not path.is_file():
        pytest.fail(f"{REPORT} is not in the zoo of this run: the build step did not finish")
    content: Any = json.loads(path.read_text(encoding="utf-8"))
    return content


def measured(key: str, fields: dict[str, Any]) -> str:
    """One greppable line of this plan, in the house format of the AR measurements."""
    return measure_line(GAP, {"key": key, **fields})


@pytest.mark.container
def test_l_04_zoo_stage_a_names_the_tools_it_was_built_with(capsys: pytest.CaptureFixture[str]) -> None:
    """The two tools decide the result, so the run writes down which ones it measured with (T-04-27)."""
    tools = report()["tools"]
    image = TOOL_VERSIONS.read_text(encoding="utf-8").strip().splitlines() if TOOL_VERSIONS.is_file() else []
    fields = {
        "soffice": tools.get("soffice", DASH),
        "qpdf": tools.get("qpdf", DASH),
        "tesseract": tools.get("tesseract", DASH),
        "image_tools": ",".join(part.strip().replace(" ", "_") for part in image) or DASH,
        "entries": len(report()["entries"]),
    }
    line = measured("l_04_zoo_stage_a_tools", fields)
    _say(capsys, line)
    record_measurement("l_04_zoo_stage_a_tools", fields)

    assert fields["soffice"] != DASH, line
    assert fields["qpdf"] != DASH, line
    assert fields["tesseract"] != DASH, line
    # The image writes the versions of its two measuring tools itself (plan 04-01).
    assert any("qpdf" in part for part in image), line


@pytest.mark.parametrize("key", STAGE_A_KEYS)
@pytest.mark.container
def test_l_04_every_class_of_stage_a_proves_itself_at_the_file_of_this_run(
    key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Recipe fidelity: the proof runs against the file this run built, never against an old one."""
    entry = classes()[key]
    held = builder().open_findings().get(key)
    # A class of the list of named open findings is built like any other and carries no entry,
    # so its file is named by its key and not by a fragment.
    path = delivered().get(key, zoo_root() / "files" / f"{key}.{entry['format']}")
    if not path.is_file():
        pytest.fail(f"{key}: the build step wrote no {path.name}")
    blob = path.read_bytes()
    result = in_the_image().probe(entry, blob)
    mute = builder().mute_channels(entry, blob)
    expected = {str(held["channel"]): sorted(str(slot) for slot in held["slots"])} if held else {}
    counterpart = entry["counterpart"]
    other = in_the_image().probe(entry, delivered()[counterpart].read_bytes()) if counterpart else None
    fields: dict[str, Any] = {
        "file": path.name,
        "bytes": len(blob),
        "found": ",".join(sorted(result.found)) or DASH,
        "where": ",".join(f"{slot}@{place}" for slot, place in sorted(result.where.items())) or DASH,
        "flags": ",".join(sorted(result.flags)) or DASH,
        "missing": ",".join(sorted(result.missing)) or DASH,
        "mute": ";".join(f"{label}:{','.join(slots)}" for label, slots in sorted(mute.items())) or DASH,
        "counter": (",".join(sorted(other.found)) or "clean") if other is not None else DASH,
        "marker": ",".join(fingerprint(value) for value in sorted(entry["markers"].values())),
    }
    # The third way of building needs one number more than found == markers. The marker of Z03 is
    # not in the source at all; qpdf writes it into the /PageLabels number tree, and the structure
    # channel reads that target through two readings: the prefixes declared in the file and the
    # computed replacement form of pypdf. found == markers is satisfied by the computed form on
    # its own, so the counted measurement of the build run is what separates the two.
    if key in builder().LABELS:
        fields["declared_prefix_hits"] = report()["entries"][key]["notes"].get("declared_prefix_hits", 0)
        fields["label_prefixes"] = report()["entries"][key]["notes"].get("label_prefixes", 0)
    line = measured(f"l_04_zoo_{key}", fields)
    _say(capsys, line)
    record_measurement(f"l_04_zoo_{key}", fields)

    # Every channel finds every slot it names, each asked alone, or the list of named open
    # findings names exactly the channel and the slots that stay mute (owner approval
    # 22.12.2026). A slot some channel found and another one missed is no longer a proof.
    assert mute == expected, line
    assert result.refused == (), line
    assert sorted(result.found) == sorted(entry["markers"]), line
    if other is not None:
        assert sorted(other.found) == [], f"{line}: the channels of this class find something in the counterpart"
    if "declared_prefix_hits" in fields:
        # Two sections of page labels, both carrying the prefix: a half applied option and a hit
        # that rests on the computed form alone are both failures here, not successes.
        assert fields["declared_prefix_hits"] >= 2, line


@pytest.mark.container
def test_l_04_every_class_of_this_plan_has_a_case_in_this_run() -> None:
    """Without ci/ in the image the parametrisation above is empty and nothing would be proved.

    The keys are read when this module is imported, and the test stage carries no
    ci/ of its own (tests/conftest.py): sandbox.yml has to mount the folder, and
    quick task 261219-d41 pulled that mount of plan 04-18 forward and named the
    place in PII_CI. An empty parametrisation is silent, so this case says it
    out loud instead.
    """
    in_the_image()
    module = builder()

    assert plan_keys() == sorted(set(module.RECIPES) | set(module.VARIANTS) | set(module.LABELS))
    assert len(plan_keys()) == 15


@pytest.mark.container
def test_l_04_the_report_of_the_run_agrees_with_the_files(capsys: pytest.CaptureFixture[str]) -> None:
    """Every entry the builder says it proved is in the zoo of this run with the size it wrote down."""
    content = report()
    root = zoo_root()
    wrong: list[str] = []
    for key, record in sorted(content["entries"].items()):
        path = root / record["file"]
        if not path.is_file():
            wrong.append(f"{key}: missing")
            continue
        if path.stat().st_size != record["bytes"]:
            wrong.append(f"{key}: size")
        if record.get("result") != "ok":
            wrong.append(f"{key}: {record.get('result')}")
        if record.get("counter_check", []) != []:
            wrong.append(f"{key}: counter check")
    fields = {"entries": len(content["entries"]), "wrong": ",".join(wrong) or DASH, "ms": content.get("ms", 0)}
    line = measured("l_04_zoo_stage_a_report", fields)
    _say(capsys, line)
    record_measurement("l_04_zoo_stage_a_report", fields)

    assert wrong == [], line
    assert sorted(content["entries"]) == plan_keys(), line


@pytest.mark.container
def test_l_04_the_structure_variants_are_proved_through_both_of_their_channels(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Pitfall 1: a class built with qpdf never rests on the raw stream pass of libqpdf alone."""
    content = report()
    module = builder()
    thin: list[str] = []
    fields: dict[str, Any] = {}
    for key in sorted(module.VARIANTS):
        record = content["entries"][key]
        hits = record["channels"]
        found = ",".join(f"{name}:{len(slots)}" for name, slots in sorted(hits.items()))
        fields[key.removeprefix("pdf_struct_")] = found
        if any(not slots for slots in hits.values()):
            thin.append(key)
    line = measured("l_04_zoo_struct_channels", fields)
    _say(capsys, line)
    record_measurement("l_04_zoo_struct_channels", fields)

    assert thin == [], line


@pytest.mark.container
def test_l_04_the_zoo_of_this_run_holds_the_manifest_fragment() -> None:
    """The fragment and the files of the run are checked against each other inside the container as well."""
    done = subprocess.run(  # noqa: S603 - a fixed command, the paths come from this test
        [sys.executable, str(ZOO / "check_manifest.py"), str(ZOO), "--files", str(zoo_root())],
        capture_output=True,
        check=False,
        timeout=120,
    )

    assert done.returncode == 0, done.stderr.decode(errors="replace")
    assert b"findings=0" in done.stdout
