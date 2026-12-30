"""Writes the published datasets. Metrics are computed on the full trace; only the stored trace is thinned."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from . import experiments as E
from . import labdata, model, parity
from .config import load, nominal

SCHEMA_VERSION = "1"
DIGITS = 7
BUCKETS = 80
STATE = ("p_m", "theta_rad", "v_m_s", "omega_rad_s")
SUMMARY = ("status", "reason", "end_s", "peak_force_N", "peak_command_N", "rms_force_N", "max_cart_m",
           "max_angle_deg", "saturation_fraction", "rise_10_90_s", "settling_2pct_s", "overshoot_pct",
           "min_position_m", "recovered", "recovery_after_s", "disturbance_outcome")


def columns(trace) -> dict:
    out = {name: trace.x[:, i] for i, name in enumerate(STATE)}
    out.update(command_N=trace.command, applied_N=trace.applied, disturbance_N=trace.disturbance)
    if trace.estimate is not None:
        out.update({f"estimate_{name}": trace.estimate[:, i] for i, name in enumerate(STATE)})
    return out


def keep_indices(cols: dict, size: int, buckets: int = BUCKETS) -> np.ndarray:
    """First and last sample, plus the minimum and maximum of every column in each time bucket."""
    keep = {0, size - 1}
    edges = np.unique(np.linspace(0, size, buckets + 1).astype(int))
    for a, b in zip(edges[:-1], edges[1:]):
        keep.add(int(a))
        for values in cols.values():
            keep.add(int(a + np.argmin(values[a:b])))
            keep.add(int(a + np.argmax(values[a:b])))
    return np.array(sorted(keep))


class Exact:
    """A value that `clean` leaves as it is: configurations keep the precision their identifiers need."""

    def __init__(self, value):
        self.value = value


def clean(value):
    """Plain JSON types, floats rounded to DIGITS significant figures; an undefined force (NaN) is null."""
    if isinstance(value, Exact):
        return value.value
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        return None if value != value else float(f"{value:.{DIGITS}g}")
    return value


def run_entry(label, trace, record, thin=True) -> dict:
    options = record["options"]
    entry = {"label": label, "schema_version": SCHEMA_VERSION, **record,
             "settings": {"reference_m": trace.reference, "horizon_s": trace.horizon, "force_cap_N": trace.cap,
                          "rail_m": options.get("rail"), "angle_limit_rad": options.get("angle_limit")},
             "events": [{"type": trace.reason, "t_s": trace.end}]}
    for key in E.CONFIG_KEYS:
        if key in entry and isinstance(entry[key], (dict, list)):
            entry[key] = Exact(entry[key])
    cols = columns(trace)
    keep = keep_indices(cols, len(trace.t)) if thin else slice(None)
    entry["samples_full"] = len(trace.t)
    entry["trace"] = {"t_s": trace.t[keep], **{k: v[keep] for k, v in cols.items()}}
    return entry


STUDIES = ("benchmark", "stress", "threshold_sweep", "angle_only", "disturbance", "sampling", "mismatch", "estimation")


def studies(thin: bool = True) -> dict:
    """name -> payload of data/<name>.json. With thin=False every trace keeps all of its samples."""
    runs = lambda generator: [run_entry(label, *result, thin=thin) for label, result in generator]
    stress = load("scenarios")["stress"]
    return {
        "benchmark": {"runs": runs(E.benchmark())},
        "stress": {"runs": runs(E.stress()),
                   "reversal_force_N": {str(a): model.fall_reversal_force(np.deg2rad(a), nominal()) for a in stress["angles_deg"]}},
        "threshold_sweep": {"rows": list(E.threshold_sweep()), "configurations": Exact(E.sweep_configurations())},
        "angle_only": {"runs": runs(E.angle_only())},
        "disturbance": {"runs": runs(E.disturbance())},
        "sampling": {"runs": runs(E.sampling()),
                     "critical_period_s": {n: E.critical_sampling_period(n) for n in stress["controllers"]}},
        "mismatch": {"rows": list(E.mismatch())},
        "estimation": {"runs": runs(E.estimation()), "seed_spread": E.estimation_seed_spread(),
                       "seed_spread_configuration": Exact(E.seed_spread_configuration())},
    }


def _write_csv(path: Path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(["" if v is None else v for v in row] for row in rows)


def write(folder: Path) -> list:
    folder.mkdir(parents=True, exist_ok=True)
    written = []

    def dump(name, payload):
        path = folder / name
        text = json.dumps(clean(payload), separators=(",", ":"), allow_nan=False)
        path.write_text(text + "\n", encoding="utf-8", newline="\n")
        written.append(path)

    dump("design.json", parity.design_data())
    dump("lab.json", labdata.build())
    for name, payload in studies().items():
        dump(f"{name}.json", {"schema_version": SCHEMA_VERSION, "study": name, **payload})
        written += write_csv(folder, name, payload)
    return written


def write_csv(folder: Path, name: str, payload: dict) -> list:
    """The CSV files of one study, which depend on nothing but its JSON payload."""
    path = folder / f"{name}.csv"
    if "rows" in payload:
        rows = clean(payload["rows"])
        flat = [[json.dumps(v) if isinstance(v, list) else v for v in r.values()] for r in rows]
        _write_csv(path, rows[0].keys(), flat)
    else:
        _write_csv(path, ["label", "run_id", "tier", *SUMMARY],
                   [[r["label"], r["run_id"], r["tier"], *[clean(r["metrics"].get(k)) for k in SUMMARY]] for r in payload["runs"]])
    written = [path]
    if name == "benchmark":
        path = folder / "benchmark_traces.csv"
        header = ["run_id", "label", "t_s", *STATE, "command_N", "applied_N", "disturbance_N"]
        rows = [[r["run_id"], r["label"], *clean([r["trace"][k][i] for k in header[2:]])]
                for r in payload["runs"] for i in range(len(r["trace"]["t_s"]))]
        _write_csv(path, header, rows)
        written.append(path)
    return written


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(folder: Path) -> dict:
    return {p.name: {"sha256": digest(p), "bytes": p.stat().st_size}
            for p in sorted(folder.iterdir()) if p.is_file() and p.name != "manifest.json"}
