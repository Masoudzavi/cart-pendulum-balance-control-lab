"""Checks the committed datasets.

1. Every file matches the SHA-256 manifest.
2. Each stored run is consistent in itself, and each CSV file follows from its JSON file.
3. Unless --hashes-only is given: every study is recomputed at full rate and compared, sample by sample at the
   stored instants, with per-signal tolerances, because the last digits differ between platforms.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cartpendulum import export, labdata, parity  # noqa: E402
from cartpendulum.verify import check_run, check_trace, differences  # noqa: E402

DATA = ROOT / "site" / "data"


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def stored_consistency() -> list:
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        for name in export.STUDIES:
            payload = load(name)
            for run in payload.get("runs", []):
                problems += [f"{name} {run['label']}: {p}" for p in check_run(run)]
            for path in export.write_csv(Path(tmp), name, payload):
                if path.read_bytes() != (DATA / path.name).read_bytes():
                    problems.append(f"{path.name} does not follow from {name}.json")
    return problems


def recomputed() -> list:
    fresh = export.studies(thin=False)
    problems = []
    for name in export.STUDIES:
        stored, new = load(name), export.clean({"schema_version": export.SCHEMA_VERSION, "study": name, **fresh[name]})
        for a, b in zip(stored.get("runs", []), new.get("runs", [])):
            problems += [f"{name} {a['label']}: {p}" for p in check_trace(a["trace"], b["trace"])]
        problems += differences(stored, new, name)[:5]
    for name, value in (("design", parity.design_data()), ("lab", labdata.build()), ("parity", parity.reference())):
        new = value if name == "parity" else export.clean(value)
        problems += differences(load(name), json.loads(json.dumps(new)), name)[:5]
    return problems


def main(rebuild=True):
    listing = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    problems = [] if listing == export.manifest(DATA) else ["manifest does not match the files in site/data"]
    problems += stored_consistency()
    if rebuild:
        problems += recomputed()
    for problem in problems[:25]:
        print(problem)
    print("data verified" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(rebuild="--hashes-only" not in sys.argv))
