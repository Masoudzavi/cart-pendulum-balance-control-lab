"""Metric definitions, version METRICS_VERSION. All are computed from the sampled trace.

rise_10_90_s      first 10 % to first 90 % crossing of the reference step, interpolated
settling_2pct_s   first sample after the last 2 % violation; None if the run stopped or never settled
peak/rms_force_N  applied actuator force
recovered         horizon completed and every sample of the final window inside all four bands
disturbance_outcome  only with a pulse: not applied, run ended early, recovered or not recovered
recovery_after_s  only if the outcome is recovered: first time after the pulse ended from which all samples
                  stay inside the bands
"""
import numpy as np

from .config import load
from .simulation import HORIZON, Trace

NOT_APPLIED, CUT_SHORT = "not applied", "run ended early"
RECOVERED, NOT_RECOVERED = "recovered", "not recovered"


def bands() -> np.ndarray:
    r = load("scenarios")["recovery"]
    return np.array([r["p_m"], np.deg2rad(r["theta_deg"]), r["v_m_s"], np.deg2rad(r["omega_deg_s"])])


def _first_crossing(t, y, level):
    hit = np.flatnonzero(y >= level)
    if not len(hit):
        return None
    i = hit[0]
    if i == 0:
        return float(t[0])
    return float(t[i - 1] + (level - y[i - 1]) * (t[i] - t[i - 1]) / (y[i] - y[i - 1]))


def _peak(u):
    """Largest magnitude of the defined values; None if the force was never defined."""
    defined = np.abs(u[np.isfinite(u)])
    return float(np.max(defined)) if len(defined) else None


def _rms(u, t):
    if not np.all(np.isfinite(u)):
        return None
    span = t[-1] - t[0]
    return float(np.sqrt(np.trapezoid(u * u, t) / span)) if span > 0 else float(abs(u[0]))


def disturbance_outcome(trace: Trace, pulse, recovered: bool) -> str:
    """NOT_APPLIED, CUT_SHORT, RECOVERED or NOT_RECOVERED, decided in physical time."""
    if pulse.force == 0 or pulse.duration <= 0 or pulse.start >= trace.end - 1e-9 or pulse.start + pulse.duration <= 0:
        return NOT_APPLIED
    if trace.reason != HORIZON:
        return CUT_SHORT
    # a push still acting when the run ends has not been recovered from
    if pulse.start + pulse.duration > trace.end + 1e-9:
        return NOT_RECOVERED
    return RECOVERED if recovered else NOT_RECOVERED


def evaluate(trace: Trace, pulse=None) -> dict:
    t, x, u = trace.t, trace.x, trace.applied
    complete = trace.reason == HORIZON
    span = trace.end - t[0]
    out = {
        "reason": trace.reason,
        "end_s": trace.end,
        "peak_force_N": _peak(u),
        "peak_command_N": _peak(trace.command),
        "rms_force_N": _rms(u, t),
        "max_cart_m": float(np.max(np.abs(x[:, 0]))),
        "max_angle_deg": float(np.rad2deg(np.max(np.abs(x[:, 1])))),
        "final_state": [float(v) for v in x[-1]],
        "saturation_fraction": 0.0,
        "saturation_s": 0.0,
        "rise_10_90_s": None,
        "settling_2pct_s": None,
        "overshoot_pct": None,
        "min_position_m": float(np.min(x[:, 0])),
        "recovered": False,
    }
    if trace.cap is not None and span > 0:
        saturated = (np.abs(trace.command) > trace.cap).astype(float)
        out["saturation_s"] = float(np.sum(saturated[:-1] * np.diff(t)))
        out["saturation_fraction"] = out["saturation_s"] / span

    r = trace.reference
    if r:
        y = x[:, 0] / r
        a, b = _first_crossing(t, y, 0.1), _first_crossing(t, y, 0.9)
        out["rise_10_90_s"] = None if a is None or b is None else b - a
        out["overshoot_pct"] = float(max(0.0, (np.max(y) - 1) * 100))
        if complete:
            violation = np.flatnonzero(np.abs(y - 1) > 0.02)
            if not len(violation):
                out["settling_2pct_s"] = 0.0
            elif violation[-1] + 1 < len(t):
                out["settling_2pct_s"] = float(t[violation[-1] + 1])

    target = np.array([r, 0, 0, 0])
    inside = np.all(np.abs(x - target) <= bands(), axis=1)
    window = load("scenarios")["recovery"]["window_s"]
    if complete and trace.end >= window:
        out["recovered"] = bool(np.all(inside[t >= trace.end - window - 1e-9]))
    if pulse is not None:
        out["recovery_after_s"] = None
        out["disturbance_outcome"] = outcome = disturbance_outcome(trace, pulse, out["recovered"])
        stop = pulse.start + pulse.duration
        if outcome == NOT_APPLIED:
            out["recovered"] = False
        if outcome == RECOVERED:
            outside = np.flatnonzero(~inside & (t >= stop))
            first = t[outside[-1] + 1] if len(outside) else stop
            out["recovery_after_s"] = float(first - stop)

    if not complete:
        out["status"] = trace.reason
    elif r:
        out["status"] = "position settled" if out["settling_2pct_s"] is not None else "not settled by horizon"
    elif out.get("disturbance_outcome") == NOT_APPLIED:
        out["status"] = "push not applied"
    else:
        out["status"] = "recovered" if out["recovered"] else "not recovered by horizon"
    return out
