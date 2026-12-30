"""Re-integrates the stored runs with this folder's own model, gains and event handling.

Usage: python validation/check_studies.py [--sweep]     (--sweep adds the 300-case sweep, several minutes)
"""
import sys

import numpy as np
from common import FAILURES, NOMINAL, check, gains, numeric, stayed_inside, stored
from scipy.integrate import solve_ivp

STOP_TOLERANCE_S = 2e-3
f, A, B = numeric()
K = gains()
h, Mt, Jt = NOMINAL["m"] * NOMINAL["l"], NOMINAL["M"] + NOMINAL["m"], NOMINAL["J"] + NOMINAL["m"] * NOMINAL["l"] ** 2
BANDS = np.array([0.02, np.deg2rad(0.5), 0.02, np.deg2rad(0.5)])


def angle_only(x):
    """Force giving theta'' = -theta - 1.4 omega, from the second acceleration solved for F."""
    _, q, v, w = x
    cos, sin = np.cos(q), np.sin(q)
    target = -q - 1.4 * w
    det = Mt * Jt - (h * cos) ** 2
    return (det * target - Mt * (h * NOMINAL["g"] * sin - NOMINAL["gamma"] * w)) / (h * cos) + NOMINAL["c"] * v + h * sin * w * w


def run(law, x0, horizon, cap=None, rail=None, angle=None, pulse=None, period=None, singular=False):
    clip = (lambda u: u) if cap is None else (lambda u: np.clip(u, -cap, cap))
    events, names = [], []

    def stop(name, fn):
        fn.terminal = True
        events.append(fn)
        names.append(name)

    if rail:
        stop("rail limit", lambda t, y: rail - abs(y[0]))
    if angle:
        stop("angle limit", lambda t, y: angle - abs(y[1]))
    if singular:
        stop("decoupling singularity", lambda t, y: np.cos(y[1]) - 1e-3)
    cuts = {0.0, float(horizon)}
    if pulse:
        cuts |= {pulse["start"], pulse["start"] + pulse["duration"]}
    if period:
        cuts |= set(np.arange(0, horizon, period).tolist())
    cuts = sorted(cuts)
    x = np.array(x0, float)
    trail, instants = [x[None]], [np.zeros(1)]
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a < 1e-9:
            continue
        push = pulse["force"] if pulse and pulse["start"] - 1e-9 <= a < pulse["start"] + pulse["duration"] - 1e-9 else 0.0
        held = clip(law(x)) if period else None
        times = None if period else np.unique(np.r_[np.arange(np.ceil(a * 50) / 50, b, 0.02), b])
        sol = solve_ivp(lambda t, y: f(y, (held if period else clip(law(y))) + push), (a, b), x, rtol=1e-8, atol=1e-10,
                        events=events or None, max_step=0.05, t_eval=times)
        if sol.t.size:
            trail.append(sol.y.T)
            instants.append(sol.t)
        if sol.status == 1:
            which = next(i for i, found in enumerate(sol.t_events) if found.size)
            return names[which], sol.t_events[which][0], np.vstack(trail), np.concatenate(instants)
        x = sol.y[:, -1]
    return "horizon", horizon, np.vstack(trail), np.concatenate(instants)


def compare(label, result, metrics):
    reason, end, trail, times = result
    same = reason == metrics["reason"] and abs(end - metrics["end_s"]) <= STOP_TOLERANCE_S * max(1.0, end)
    if same and reason == "horizon" and "recovered" in metrics and label.split()[0] != "angle_only":
        same = stayed_inside(times, trail, BANDS) == metrics["recovered"]
    return same


for study in ("stress", "disturbance", "sampling", "angle_only"):
    bad, runs = [], stored(study)["runs"]
    for r in runs:
        o = r["options"]
        iol = r["controller"]["kind"] == "iol"
        law = angle_only if iol else (lambda x, k=K[r["controller"]["name"]]: -k @ x)
        result = run(law, o.get("x0", [0, 0, 0, 0]), o["horizon"], o.get("cap"), o.get("rail"), o.get("angle_limit"),
                     o.get("pulse"), o.get("sample_period"), singular=iol)
        if not compare(f"{study} {r['label']}", result, r["metrics"]):
            bad.append((r["label"], result[0], round(float(result[1]), 4), r["metrics"]["reason"], r["metrics"]["end_s"]))
    check(not bad, f"{study}: {len(runs) - len(bad)} of {len(runs)} runs have the stored outcome and stop time {bad}")

if "--sweep" in sys.argv:
    bad, rows = [], stored("threshold_sweep")["rows"]
    for r in rows:
        k = K[r["controller"]]
        reason, end, trail, times = run(lambda x: -k @ x, [0, np.deg2rad(r["angle_deg"]), 0, 0], 70.0, r["force_cap_N"], 2.5, np.deg2rad(30))
        status = reason if reason != "horizon" else ("recovered" if stayed_inside(times, trail, BANDS) else "not recovered by horizon")
        if status != r["status"] or abs(end - r["end_s"]) > STOP_TOLERANCE_S * max(1.0, end):
            bad.append((r["controller"], r["angle_deg"], r["force_cap_N"], status, r["status"]))
    check(not bad, f"sweep: {len(rows) - len(bad)} of {len(rows)} match {bad[:3]}")
raise SystemExit(f"{len(FAILURES)} failure(s)" if FAILURES else 0)
