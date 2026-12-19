"""Test-only probe for quick 261218-q8v: what does the element path cost in the office walk?

    python -I office_walk_bench.py [size ...]        default: 2500 5000 10000 20000

Per size TWO chains are built and read, because the walk has two ways through
`_steps` and a benchmark on one of them would miss the other:

    prefixed    the `w:style` chain of test_a_very_deep_chain_resolves_fast,
                every step `w:style[n]`.
    default     an extra part whose ROOT lies in the default namespace, with as
                many same-named children; every step is a `*` step (T-q8v-03).
                It is NOT built with _styles(), which gives a prefixed
                `w:styles`, but as raw XML, and the first run checks that the
                paths of that part really carry `*` steps: otherwise the probe
                would measure the same case twice.

Per size and variant: build time, read time, resolve time, each as processor
time AND wall clock, plus the factor against the previous size. The bounds of
the suite run on processor time; the wall clock is only reported, because it
grew by up to 3.6 fold under several executors on 18.12.2026.

No network, no process start, writes only into a temporary directory.
Exit 2 on a wrong argument or when the default namespace chain carries no `*`.
"""

import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.conftest import ci_module

from pii_redaction_backend.index import office, office_display

SIZES = (2500, 5000, 10000, 20000)
DEFAULT_NS = "urn:bench:default"


def _prefixed(size: int) -> bytes:
    """The style chain of today: w:styles with size prefixed w:style children."""
    make = ci_module("make_index_fixtures")
    styles = '<w:style w:type="paragraph" w:styleId="S0"><w:rPr><w:vanish/></w:rPr></w:style>' + "".join(
        f'<w:style w:type="paragraph" w:styleId="S{n}"><w:basedOn w:val="S{n - 1}"/></w:style>' for n in range(1, size)
    )
    body = make._para("Bench", ppr=f'<w:pPr><w:pStyle w:val="S{size - 1}"/></w:pPr>')
    return make._docx(body, parts=(make._styles(styles),), relations=(make.STYLES_RELATION,))


def _default_ns(size: int) -> bytes:
    """A DOCX with an extra part whose root and children all lie in the default namespace."""
    make = ci_module("make_index_fixtures")
    children = "".join(f'<leaf n="{n}"/>T{n};' for n in range(size))
    part = f'<?xml version="1.0" encoding="UTF-8"?><root xmlns="{DEFAULT_NS}">{children}</root>'
    return make._docx(make._para("Bench"), parts=(("word/bench.xml", part, ""),))


VARIANTS = {"prefixed": _prefixed, "default-ns": _default_ns}


def _timed(work: Any) -> tuple[Any, float, float]:
    cpu, wall = time.process_time(), time.monotonic()
    answer = work()
    return answer, time.process_time() - cpu, time.monotonic() - wall


def _star_steps(result: Any) -> int:
    """Anchors whose element carries a `*` step, asked through the product's own label function.

    Since quick 261219-4j6 the anchor carries a number, so the step has to be asked of
    office.path_of(). That call builds the element table per number, so the count is memoised per
    distinct number and runs OUTSIDE every timed window; the measured times are unaffected.
    """
    found = 0
    for unit in result.units:
        root = result.trees[unit.part]
        labels: dict[int, str] = {}
        for anchor in unit.anchors:
            label = labels.get(anchor.element)
            if label is None:
                label = office.path_of(root, anchor.element)
                labels[anchor.element] = label
            if "/*[" in label or label == "/*":
                found += 1
    return found


def run(sizes: tuple[int, ...]) -> int:
    print(f"{'variant':11} {'size':>6} {'build_cpu':>9} {'read_cpu':>9} {'read_wall':>9} {'resolve_cpu':>11} {'x':>6}")
    stars_seen = 0
    with tempfile.TemporaryDirectory() as folder:
        outdir = Path(folder)
        for name, make in VARIANTS.items():
            before = 0.0
            for size in sizes:
                path = outdir / f"{name}-{size}.docx"
                data, build_cpu, _ = _timed(lambda size=size, make=make: make(size))
                path.write_bytes(data)
                result, read_cpu, read_wall = _timed(lambda path=path: office.office_units(path, "docx"))
                _, resolve_cpu, _ = _timed(lambda result=result: office_display.resolve_visibility(result))
                if name == "default-ns":
                    stars_seen += _star_steps(result)
                factor = read_cpu / before if before > 0 else 0.0
                print(
                    f"{name:11} {size:>6} {build_cpu:>9.2f} {read_cpu:>9.2f} {read_wall:>9.2f} "
                    f"{resolve_cpu:>11.2f} {factor:>6.2f}"
                )
                before = read_cpu
                path.unlink()
    if stars_seen == 0:
        print("FAIL: the default namespace chain carries no star step, the probe measured one case twice")
        return 2
    print(f"star step anchors in the default namespace runs: {stars_seen}")
    return 0


def main(argv: list[str]) -> int:
    try:
        sizes = tuple(int(item) for item in argv) or SIZES
    except ValueError:
        print(__doc__)
        return 2
    if any(size < 1 for size in sizes):
        print(__doc__)
        return 2
    return run(sizes)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
