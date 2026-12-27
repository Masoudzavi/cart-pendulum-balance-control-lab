"""Rebuilds site/data and its manifest. Usage: python scripts/build_data.py [output-folder]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cartpendulum import export, parity  # noqa: E402

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site" / "data"
export.write(folder)
if len(sys.argv) <= 1:
    import runpy

    runpy.run_path(str(ROOT / "scripts" / "build_parity.py"), run_name="__main__")
listing = export.manifest(folder)
(folder / "manifest.json").write_text(json.dumps(listing, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"{len(listing)} files, {sum(f['bytes'] for f in listing.values()) / 1e6:.2f} MB")
