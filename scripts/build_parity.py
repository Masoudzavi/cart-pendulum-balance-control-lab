"""Writes site/data/parity.json, the Python reference the browser engine is tested against."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cartpendulum import parity  # noqa: E402

out = Path(__file__).resolve().parents[1] / "site" / "data" / "parity.json"
out.write_text(json.dumps(parity.reference(), separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8", newline="\n")
print(out.stat().st_size, "bytes")
