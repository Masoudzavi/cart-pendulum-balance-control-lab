"""Checks stored datasets against freshly computed full-rate runs.

Stored traces are thinned, and which samples survive can differ between platforms. Every stored sample is
therefore compared with the fresh sample at the same instant. Nothing is interpolated, so nothing can be
compared past the instant at which a run stopped.
"""
import math

import numpy as np

# signal: (absolute, relative) tolerance. Stored values carry 7 significant digits.
TOLERANCE = {
    "t_s": (2e-5, 0.0),
    "p_m": (2e-5, 1e-5),
    "theta_rad": (2e-6, 1e-5),
    "v_m_s": (2e-5, 1e-5),
    "omega_rad_s": (2e-5, 1e-5),
    "command_N": (2e-3, 1e-4),
    "applied_N": (2e-3, 1e-4),
    "disturbance_N": (1e-9, 0.0),
}
BUCKETS = 80


def tolerance(column: str):
    return TOLERANCE[column.removeprefix("estimate_")]


def close(a, b, column: str):
    absolute, relative = tolerance(column)
    return np.abs(np.asarray(a) - np.asarray(b)) <= absolute + relative * np.abs(np.asarray(b))


def check_trace(stored: dict, full: dict) -> list:
    """Problems found in a stored (thinned) trace, given the fresh full-rate trace."""
    if stored.keys() != full.keys():
        return ["columns differ"]
    t, ft = np.asarray(stored["t_s"], float), np.asarray(full["t_s"], float)
    if any(len(stored[k]) != len(t) for k in stored):
        return ["columns have different lengths"]
    if len(t) < 2 or np.any(np.diff(t) <= 0):
        return ["time is not strictly increasing"]
    problems = []
    if not close(t[0], ft[0], "t_s"):
        problems.append("first sample is not the start of the run")
    if not close(t[-1], ft[-1], "t_s"):
        problems.append(f"last sample at {t[-1]} s, the run ends at {ft[-1]} s")
    if t[-1] > ft[-1] + TOLERANCE["t_s"][0]:
        problems.append("samples continue past the end of the run")
    right = np.clip(np.searchsorted(ft, t), 1, len(ft) - 1)
    index = np.where(np.abs(ft[right - 1] - t) <= np.abs(ft[right] - t), right - 1, right)
    off = ~close(t, ft[index], "t_s")
    if off.any():
        return problems + [f"{int(off.sum())} stored instants are not samples of the run, first at {t[off][0]} s"]
    if np.any(np.diff(index) <= 0):
        problems.append("two stored samples refer to the same instant")
    # thinning keeps something from every one of the 80 intervals, so no long stretch may be missing
    if np.max(np.diff(index)) > 2 * math.ceil(len(ft) / BUCKETS) + 1:
        problems.append("a stretch of the run is missing from the stored trace")
    for column in stored:
        if column == "t_s":
            continue
        values, fresh = np.asarray(stored[column], float), np.asarray(full[column], float)
        bad = ~close(values, fresh[index], column)
        if bad.any():
            first = int(np.argmax(bad))
            problems.append(f"{column}: {int(bad.sum())} samples differ, first at t = {t[first]} s ({values[first]} != {fresh[index][first]})")
        for extreme in (np.min, np.max):
            if not close(extreme(values), extreme(fresh), column):
                problems.append(f"{column}: an extreme of the run is missing")
    return problems


def check_run(run: dict) -> list:
    """Internal consistency of one stored run: trace, terminal event and metrics must agree."""
    trace, m = run["trace"], run["metrics"]
    last = trace["t_s"][-1]
    problems = []
    if not close(last, m["end_s"], "t_s") or not close(run["events"][0]["t_s"], last, "t_s"):
        problems.append("end time, terminal event and last sample disagree")
    if run["events"][0]["type"] != m["reason"]:
        problems.append("terminal event and metric reason disagree")
    final = [trace[k][-1] for k in ("p_m", "theta_rad", "v_m_s", "omega_rad_s")]
    for name, a, b in zip(("p_m", "theta_rad", "v_m_s", "omega_rad_s"), final, m["final_state"]):
        if not close(a, b, name):
            problems.append(f"final {name} differs from the metric")
    peaks = (("peak_force_N", np.max(np.abs(trace["applied_N"]))), ("peak_command_N", np.max(np.abs(trace["command_N"]))),
             ("max_cart_m", np.max(np.abs(trace["p_m"]))))
    for name, value in peaks:
        if not math.isclose(m[name], value, rel_tol=2e-6, abs_tol=2e-6):
            problems.append(f"{name} does not match the stored trace")
    return problems


def differences(a, b, where="", rel=1e-4, absolute=1e-6) -> list:
    """Structural comparison with a tolerance, for everything that is not a trace."""
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return [f"{where}: keys differ"]
        return [d for k in a if k != "trace" for d in differences(a[k], b[k], f"{where}/{k}", rel, absolute)]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{where}: length {len(a)} != {len(b)}"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in differences(x, y, f"{where}/{i}", rel, absolute)]
    if isinstance(a, float) and isinstance(b, (int, float)):
        return [] if math.isclose(a, b, rel_tol=rel, abs_tol=absolute) else [f"{where}: {a} != {b}"]
    return [] if a == b else [f"{where}: {a!r} != {b!r}"]
