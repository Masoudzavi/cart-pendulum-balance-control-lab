"""Scenarios shared by the Python reference and the browser engine, with the design data it needs."""
import numpy as np

from . import controllers, linear, metrics
from .config import load, nominal
from .simulation import Observer, Pulse, simulate

TILT = float(np.deg2rad(30))


def design_data() -> dict:
    """Everything the browser engine needs. It receives these gains; only the placement experiment designs its own."""
    plant = nominal()
    A, B = linear.state_space(plant)
    cfg = load("scenarios")["estimation"]
    period = cfg["sample_period_s"]
    law = controllers.angle_only()
    observer = Observer((0, 1), tuple(cfg["observer_poles_s"]), (0, 0), cfg["seed"])
    Ad, Bd, C, L = observer.design(plant, period)
    return {
        "plant": plant.as_dict(),
        "A": A.tolist(),
        "B": B.tolist(),
        "controllers": {**{n: c.as_dict() for n, c in controllers.design_set().items()}, law.name: law.as_dict()},
        "observer": {"sample_period_s": period, "sensors": [0, 1], "poles_s": cfg["observer_poles_s"],
                     "Ad": Ad.tolist(), "Bd": Bd.tolist(), "C": C.tolist(), "L": L.tolist()},
        "bands": metrics.bands().tolist(),
        "recovery_window_s": load("scenarios")["recovery"]["window_s"],
    }


def cases() -> list:
    two, five = float(np.deg2rad(2)), float(np.deg2rad(5))
    rail = dict(cap=100.0, rail=2.5, angle_limit=TILT)
    push = {"start": 1.0, "duration": 0.5, "force": 100.0}
    noisy = {"seed": 2026, "noise_std": [0.002, float(np.deg2rad(0.1))]}
    base = [
        ("step-pp-linear", "PP", {"reference": 1.0, "horizon": 70.0, "dynamics": "linear"}),
        ("step-lqr-nonlinear", "LQR R=0.01", {"reference": 1.0, "horizon": 70.0}),
        ("rail-pp", "PP", {"x0": [0, five, 0, 0], **rail}),
        ("saturated-lqr", "LQR R=0.1", {"x0": [0, five, 0, 0], **rail}),
        ("recovery-lqr", "LQR R=0.01", {"x0": [0, five, 0, 0], **rail}),
        ("angle-limit", "PP", {"x0": [0, five, 0, 0], "cap": 50.0, "rail": 2.5, "angle_limit": TILT}),
        ("angle-only", "Angle-only", {"x0": [0, 0.2, 0, 0], "horizon": 10.0}),
        ("angle-only-rail", "Angle-only", {"x0": [0, 0.2, 0, 0], "horizon": 10.0, "rail": 2.5}),
        ("angle-only-capped", "Angle-only", {"x0": [0, 0.2, 0, 0], "horizon": 10.0, "rail": 2.5, "cap": 150.0}),
        ("pulse", "LQR R=0.1", {"cap": 200.0, "rail": 2.5, "angle_limit": TILT, "pulse": push}),
        ("sampled", "LQR R=0.01", {"x0": [0, two, 0, 0], "horizon": 20.0, "sample_period": 0.1}),
        ("observer-noise", "LQR R=0.1", {"x0": [0, two, 0, 0], "horizon": 20.0, "sample_period": 0.01, "observer": noisy}),
    ]
    return [{"id": i, "controller": c, "options": o} for i, c, o in base]


def run_case(case: dict):
    cfg = load("scenarios")["estimation"]
    name, options = case["controller"], dict(case["options"])
    law = controllers.angle_only() if name == "Angle-only" else controllers.design_set()[name]
    pulse = options.pop("pulse", None)
    if pulse:
        options["pulse"] = pulse = Pulse(**pulse)
    obs = options.pop("observer", None)
    if obs:
        options["observer"] = Observer((0, 1), tuple(cfg["observer_poles_s"]), tuple(obs["noise_std"]), obs["seed"])
    trace = simulate(law, **options)
    return trace, metrics.evaluate(trace, pulse)


def reference(samples: int = 41) -> dict:
    out = []
    for case in cases():
        trace, result = run_case(case)
        index = np.unique(np.linspace(0, len(trace.t) - 1, samples).astype(int))
        rows = [[float(trace.t[i]), *map(float, trace.x[i]), float(trace.command[i]), float(trace.applied[i]),
                 float(trace.disturbance[i])] for i in index]
        entry = {**case, "rows": len(trace.t), "index": index.tolist(), "samples": rows, "metrics": result}
        if trace.estimate is not None:
            entry["estimates"] = [list(map(float, trace.estimate[i])) for i in index]
        out.append(entry)
    return {"design": design_data(), "cases": out}
