"""Every dataset the project publishes, built from configs/scenarios.json.

A run is described by a controller name and plain options, so that its full configuration can be
stored next to its result and hashed into a run id.
"""
import hashlib
import json
from functools import lru_cache

import numpy as np
from scipy.optimize import brentq

from . import METRICS_VERSION, MODEL_VERSION, controllers, linear, metrics, model
from .config import load, nominal
from .simulation import Observer, Pulse, simulate

SENSORS = {"position+angle": (0, 1), "position": (0,), "angle": (1,)}
SOLVER = {"method": "DOP853", "rtol": 1e-9, "atol": 1e-11, "max_step": 0.05, "output_step": 0.01}


@lru_cache(maxsize=None)
def design(historical: bool = False):
    return controllers.design_set(historical=historical)


def controller(name: str, historical: bool = False):
    return controllers.angle_only() if name == "Angle-only" else design(historical)[name]


def build_observer(spec: dict) -> Observer:
    cfg = load("scenarios")["estimation"]
    sensors = SENSORS[spec.get("sensors", "position+angle")]
    start = tuple(spec.get("initial_estimate", (0.0, 0.0, 0.0, 0.0)))
    return Observer(sensors, tuple(cfg["observer_poles_s"]), tuple(spec["noise_std"]), spec["seed"], start)


def execute(name: str, options: dict, tier: str = "N", plant_factors: dict | None = None, historical: bool = False):
    """Runs one scenario. Returns (trace, record) where record holds config, metrics and run id."""
    law = controller(name, historical)
    kwargs = dict(options)
    plant = nominal()
    for key, factor in (plant_factors or {}).items():
        plant = plant.scaled(key, factor)
    pulse = Pulse(**kwargs.pop("pulse")) if kwargs.get("pulse") else None
    kwargs.pop("pulse", None)
    observer = build_observer(kwargs.pop("observer")) if kwargs.get("observer") else None
    kwargs.pop("observer", None)
    trace = simulate(law, plant=plant, pulse=pulse, observer=observer, **kwargs)
    config = {
        "tier": tier,
        "model_version": MODEL_VERSION,
        "metrics_version": METRICS_VERSION,
        "plant": plant.as_dict(),
        "controller": law.as_dict(),
        "options": options,
        "solver": SOLVER,
    }
    if observer is not None:
        config["observer"] = {"sensors": list(observer.sensors), "poles_s": list(observer.poles),
                              "initial_estimate": list(observer.initial_estimate)}
    config = exported(config)
    run_id = run_id_of(config)
    return trace, {"run_id": run_id, **config, "metrics": metrics.evaluate(trace, pulse)}


GAINS = ("K", "kr")


def exported(value, digits=None):
    """A configuration as it is written to JSON: plain types at full precision, computed gains at 8 digits.

    This is what `run_id_of` hashes (apart from writing 100 as 100.0), so an exported configuration
    gives back its identifier exactly. It is separate from the rounding applied to results.
    """
    if isinstance(value, dict):
        return {k: exported(v, 8 if digits is None and k in GAINS else digits) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [exported(v, digits) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if digits is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    return float(f"{value:.{digits}g}")


def run_id_of(config: dict) -> str:
    """Identifier of an experiment: a hash of its whole configuration.

    Everything that was chosen (plant, initial state, inputs, limits, solver, noise seed, starting estimate)
    counts at full precision. Only the computed feedback gains are rounded, to 8 significant digits, because
    their last bits depend on the platform's linear algebra. 100 and 100.0 are the same value.
    """

    def normal(value, digits=None):
        if isinstance(value, dict):
            return {k: normal(v, 8 if digits is None and k in GAINS else digits) for k, v in value.items()}
        if isinstance(value, (list, tuple, np.ndarray)):
            return [normal(v, digits) for v in value]
        if isinstance(value, np.generic):
            value = value.item()
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return value
        return float(value) if digits is None else float(f"{value:.{digits}g}")

    return hashlib.sha256(json.dumps(normal(config), sort_keys=True).encode()).hexdigest()[:12]


def _radians(deg):
    return float(np.deg2rad(deg))


def benchmark():
    cfg = load("scenarios")["benchmark"]
    options = {"reference": cfg["reference_m"], "horizon": cfg["horizon_s"]}
    for name in design():
        yield f"C {name}", execute(name, {**options, "dynamics": "linear"}, "C")
        yield f"N {name}", execute(name, options, "N")
        # the historical gains on the historical matrix
        A, B = linear.historical_state_space(nominal())
        yield f"H {name}", _historical_step(name, A, B, options)


def _historical_step(name, A, B, options):
    """Exact linear response of the historical model (tier H)."""
    from .simulation import HORIZON, Trace

    law = controller(name, historical=True)
    step = 0.01
    Ad, Bd = linear.discretize(A - np.outer(B, law.K), B * law.kr * options["reference"], step)
    t = np.arange(int(round(options["horizon"] / step)) + 1) * step
    x = np.zeros((len(t), 4))
    for i in range(1, len(t)):
        x[i] = Ad @ x[i - 1] + Bd
    u = law.kr * options["reference"] - x @ np.array(law.K)
    trace = Trace(t, x, u, u, np.zeros_like(t), HORIZON, options["horizon"], options["reference"], None)
    config = {"tier": "H", "model_version": MODEL_VERSION, "metrics_version": METRICS_VERSION, "plant": nominal().as_dict(),
              "controller": law.as_dict(), "options": {**options, "dynamics": "historical linear matrix"},
              "solver": {"method": "exact zero-input discretisation", "output_step": step}}
    config = exported(config)
    run_id = run_id_of(config)
    return trace, {"run_id": run_id, **config, "metrics": metrics.evaluate(trace)}


def _bounded(cfg, angle=0.0, cap=None):
    return {"x0": [0.0, _radians(angle), 0.0, 0.0], "cap": cap, "rail": cfg["rail_m"],
            "angle_limit": _radians(cfg["angle_limit_deg"]), "horizon": cfg["horizon_s"]}


def stress():
    cfg = load("scenarios")["stress"]
    for name in cfg["controllers"]:
        for angle in cfg["angles_deg"]:
            for cap in cfg["force_caps_N"]:
                yield f"{name} | {angle} deg | {cap} N", execute(name, _bounded(cfg, angle, float(cap)))


def threshold_sweep():
    """Tier X: a finer grid around the fall-reversal force. Sampled outcomes, not a basin."""
    base, cfg = load("scenarios")["stress"], load("scenarios")["threshold_sweep"]
    for name in base["controllers"]:
        for angle in cfg["angles_deg"]:
            for cap in cfg["force_caps_N"]:
                _, record = execute(name, _bounded(base, angle, float(cap)), "X")
                yield {
                    "controller": name, "angle_deg": angle, "force_cap_N": cap, "run_id": record["run_id"],
                    "status": record["metrics"]["status"], "end_s": record["metrics"]["end_s"],
                    "reversal_force_N": model.fall_reversal_force(_radians(angle), nominal()),
                }


CONFIG_KEYS = ("tier", "model_version", "metrics_version", "plant", "controller", "options", "solver", "observer")


def configuration(record: dict) -> dict:
    """The part of a stored run that its identifier is computed from."""
    return {k: record[k] for k in CONFIG_KEYS if k in record}


def sweep_configurations() -> dict:
    """One full configuration per controller; a sweep row changes only the initial angle and the force limit."""
    base = load("scenarios")["stress"]
    return {name: configuration(execute(name, _bounded(base, 0.0, 1.0), "X")[1]) for name in base["controllers"]}


def sweep_row_configuration(configurations: dict, row: dict) -> dict:
    config = configurations[row["controller"]]
    options = {**config["options"], "x0": [0.0, _radians(row["angle_deg"]), 0.0, 0.0], "cap": float(row["force_cap_N"])}
    return {**config, "options": options}


def seed_configuration(configuration_: dict, seed: int) -> dict:
    observer = {**configuration_["options"]["observer"], "seed": seed}
    return {**configuration_, "options": {**configuration_["options"], "observer": observer}}


def angle_only():
    cfg, limits = load("scenarios")["angle_only"], load("scenarios")["stress"]
    base = {"x0": [0.0, cfg["initial_angle_rad"], 0.0, 0.0], "horizon": cfg["horizon_s"]}
    yield "ideal unlimited", execute("Angle-only", base, "N")
    yield "rail bounded", execute("Angle-only", {**base, "rail": limits["rail_m"]}, "X")
    yield "rail and 150 N bounded", execute("Angle-only", {**base, "rail": limits["rail_m"], "cap": 150.0}, "X")


def disturbance():
    cfg = load("scenarios")["disturbance"]
    for name in cfg["controllers"]:
        for force in cfg["forces_N"]:
            pulse = {"start": cfg["start_s"], "duration": cfg["duration_s"], "force": float(force)}
            options = {**_bounded(cfg, 0.0, float(cfg["force_cap_N"])), "pulse": pulse}
            yield f"{name} | {force} N push", execute(name, options, "X")


def critical_sampling_period(name: str, upper: float = 3.0) -> float | None:
    """First sample period at which the sampled linear loop loses stability (zero-order hold)."""
    A, B = linear.state_space(nominal())
    K = np.array(design()[name].K)
    excess = lambda h: linear.sampled_spectral_radius(A, B, K, h) - 1
    grid = np.linspace(0.001, upper, 600)
    for a, b in zip(grid[:-1], grid[1:]):
        if excess(b) > 0:
            return float(brentq(excess, a, b, xtol=1e-10))
    return None


def sampling():
    cfg, limits = load("scenarios")["sampling"], load("scenarios")["stress"]
    for name in limits["controllers"]:
        for period in cfg["periods_s"]:
            options = {"x0": [0.0, _radians(cfg["initial_angle_deg"]), 0.0, 0.0], "rail": limits["rail_m"],
                       "angle_limit": _radians(limits["angle_limit_deg"]), "horizon": cfg["horizon_s"],
                       "sample_period": period}
            yield f"{name} | {period} s", execute(name, options, "X")


def seed_spread_configuration() -> dict:
    name, base = load("scenarios")["estimation"]["controller"], _estimation_base()
    return configuration(execute(name, {**base, "observer": estimation_options()}, "X")[1])


def stable_factor_range(name: str, parameter: str, low: float, high: float):
    """Range of one plant-parameter factor, around 1, over which the nominal gains stay stable (linear)."""
    K = np.array(design()[name].K)

    def abscissa(factor):
        A, B = linear.state_space(nominal().scaled(parameter, factor))
        return max(np.linalg.eigvals(A - np.outer(B, K)).real)

    edges = []
    for bound in (low, high):
        previous, edge = 1.0, None
        for factor in np.geomspace(1.0, bound, 400)[1:]:
            if abscissa(factor) >= 0:
                edge = float(brentq(abscissa, previous, factor, xtol=1e-10))
                break
            previous = factor
        edges.append(edge)
    return edges


def mismatch():
    """None means no stability loss was found inside the scanned range."""
    cfg, names = load("scenarios")["mismatch"], load("scenarios")["stress"]["controllers"]
    low, high = cfg["factor_range"]
    for name in names:
        for parameter in cfg["parameters"]:
            lower, upper = stable_factor_range(name, parameter, low, high)
            yield {"controller": name, "parameter": parameter, "scanned": [low, high],
                   "lower_factor": lower, "upper_factor": upper}


def estimation_options(sensors="position+angle", noisy=True, seed=None):
    cfg = load("scenarios")["estimation"]
    noise = {"position+angle": [cfg["noise_std_position_m"], _radians(cfg["noise_std_angle_deg"])],
             "position": [cfg["noise_std_position_m"]]}[sensors]
    return {"sensors": sensors, "seed": cfg["seed"] if seed is None else seed,
            "noise_std": noise if noisy else [0.0] * len(noise)}


def estimation_error(trace) -> list:
    """RMS estimation error per state over the second half of the run."""
    half = trace.t >= trace.end / 2
    return [float(v) for v in np.sqrt(np.mean((trace.x[half] - trace.estimate[half]) ** 2, axis=0))]


def _estimation_base():
    cfg, limits = load("scenarios")["estimation"], load("scenarios")["stress"]
    return {"x0": [0.0, _radians(cfg["initial_angle_deg"]), 0.0, 0.0], "rail": limits["rail_m"],
            "angle_limit": _radians(limits["angle_limit_deg"]), "horizon": cfg["horizon_s"],
            "sample_period": cfg["sample_period_s"]}


def estimation():
    name, base = load("scenarios")["estimation"]["controller"], _estimation_base()
    cases = [
        ("measured state", base, None),
        ("observer, no noise", {**base, "observer": estimation_options(noisy=False)}, None),
        ("observer, no noise, estimate started at the true angle",
         {**base, "observer": {**estimation_options(noisy=False), "initial_estimate": base["x0"]}}, None),
        ("observer, sensor noise", {**base, "observer": estimation_options()}, None),
        ("observer, noise, pendulum mass +20 %", {**base, "observer": estimation_options()}, {"m": 1.2}),
        ("position sensor only, no noise", {**base, "observer": estimation_options("position", noisy=False)}, None),
        ("position sensor only, noise", {**base, "observer": estimation_options("position")}, None),
    ]
    for label, options, factors in cases:
        trace, record = execute(name, options, "X", factors)
        if trace.estimate is not None:
            record["estimation_rms"] = estimation_error(trace)
        yield label, (trace, record)


def estimation_seed_spread(seeds=range(2026, 2036)):
    """The same noisy case over several seeds, so that no single draw is presented as typical."""
    name, base = load("scenarios")["estimation"]["controller"], _estimation_base()
    out = []  # each row is seed_configuration(seed_spread_configuration(), seed)
    for seed in seeds:
        trace, record = execute(name, {**base, "observer": estimation_options(seed=seed)}, "X")
        out.append({"seed": seed, "run_id": record["run_id"], "status": record["metrics"]["status"],
                    "rms_force_N": record["metrics"]["rms_force_N"], "estimation_rms": estimation_error(trace)})
    return out
