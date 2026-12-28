"""Checks the committed datasets: hashes against the manifest, then numbers against a fresh rebuild.

Rebuilt numbers are compared with a tolerance, because the last digits differ between platforms.
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cartpendulum import export  # noqa: E402

DATA = ROOT / "site" / "data"


def summary(trace):
    """First, last, lowest and highest value of each column. Thinning keeps all four."""
    return {k: [v[0], v[-1], min(v), max(v)] for k, v in trace.items()}


def differences(a, b, where="", rel=1e-4, absolute=1e-6):
    if where.endswith("/trace") and isinstance(a, dict) and isinstance(b, dict):
        a, b = summary(a), summary(b)
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return [f"{where}: keys differ"]
        return [d for k in a for d in differences(a[k], b[k], f"{where}/{k}")]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{where}: length {len(a)} != {len(b)}"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in differences(x, y, f"{where}/{i}")]
    if isinstance(a, float) and isinstance(b, (int, float)):
        return [] if math.isclose(a, b, rel_tol=rel, abs_tol=absolute) else [f"{where}: {a} != {b}"]
    return [] if a == b else [f"{where}: {a!r} != {b!r}"]


def main(rebuild=True):
    listing = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    problems = [] if listing == export.manifest(DATA) else ["manifest does not match the files in site/data"]
    if rebuild:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(ROOT / "scripts" / "build_data.py"), tmp], check=True)
            for path in sorted(Path(tmp).glob("*.json")):
                if path.name != "manifest.json":
                    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
                    problems += differences(load(DATA / path.name), load(path), path.name)[:5]
    for problem in problems[:20]:
        print(problem)
    print("data verified" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(rebuild="--hashes-only" not in sys.argv))
