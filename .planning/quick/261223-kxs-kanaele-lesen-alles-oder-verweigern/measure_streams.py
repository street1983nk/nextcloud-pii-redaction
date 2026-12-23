"""Welche Ströme ein Leser aus ci/zoo/proof.py heute übergeht, je Datei mit Filter und Grund.

Aufruf: uv run python measure_streams.py <proof.py> <datei-oder-ordner> ...   (aus backend/)

Misst mit dem genannten proof.py und nennt je Datei: Zahl der Ströme, was gelesen wird, und jede
Gruppe übergangener Ströme als (Filter, Rolle, Grund). Dateien außerhalb des Repos erscheinen nur
als Summe ihres Ordners, nie mit Namen.
"""

import importlib.util
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def words(value) -> str:
    if value is None:
        return "ohne"
    if isinstance(value, list):
        return "+".join(str(one) for one in value)
    return str(value)


def rows(proof, glyphs, data: bytes):
    """(Filter, Rolle, was heute geschieht) je Strom, dazu das Stück."""
    for number, keyword, begin, end in proof.stream_spans(data):
        head = data[max(0, keyword - 65536) : keyword]
        body = head[max(0, head.rfind(b"obj")) :][3:]
        value = glyphs._value(body)
        table = value if isinstance(value, dict) else {}
        closed = head.rstrip().endswith(b">>")
        role = str(table.get("Subtype") or table.get("Type") or ("-" if table else "kein Wörterbuch"))
        if not closed:
            role = "kein Strom (vor dem Wort steht kein >>)"
        name = words(table.get("Filter"))
        parms = table.get("DecodeParms")
        first = parms[-1] if isinstance(parms, list) and parms else parms
        if isinstance(first, dict) and first.get("Predictor", 1) != 1:
            name += f" Predictor {first['Predictor']}"
        if end < 0:
            yield name, role, "endet nicht", 0
            continue
        out, wrong = proof.inflate_checked(data[begin:end])
        if out is None and name == "ohne":
            what = "roh gelesen"
        elif out is None:
            what = "übergangen"
        else:
            what = {"": "gelesen", "limit": "an der Grenze abgeschnitten", "short": "endet zu früh"}[wrong]
        yield name, role, what, len(out or b"")


def main(argv: list[str]) -> int:
    proof = load(Path(argv[0]).resolve(), "measured_proof")
    glyphs = proof.glyphs()
    for given in argv[1:]:
        place = Path(given).resolve()
        files = sorted(place.rglob("*.pdf")) if place.is_dir() else [place]
        inside = REPO in place.parents or "stage_a" in place.parts or "built" in place.parts
        total: Counter = Counter()
        carriers: Counter = Counter()
        biggest = 0
        for path in files:
            data = path.read_bytes()
            plain = data
            if b"/Encrypt" in data:
                plain = proof.decrypted(data) or data
            counted: Counter = Counter()
            size = 0
            for name, role, what, length in rows(proof, glyphs, plain):
                counted[name, role, what] += 1
                size += length
            biggest = max(biggest, size)
            total.update(counted)
            carriers.update(counted.keys())
            if inside:
                odd = {key: n for key, n in counted.items() if key[2] not in ("gelesen", "roh gelesen")}
                said = "; ".join(f"{n}x {k[0]} [{k[1]}] {k[2]}" for k, n in sorted(odd.items())) or "nichts übergangen"
                print(f"{path.name}: {sum(counted.values())} Ströme; {said}")
        print(f"== {len(files)} Dateien, größte entpackte Summe {biggest} Byte")
        for key, n in sorted(total.items(), key=lambda one: (one[0][2], -one[1])):
            print(f"   {n:6d} Ströme in {carriers[key]:4d} Dateien | {key[0]} | {key[1]} | {key[2]}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
