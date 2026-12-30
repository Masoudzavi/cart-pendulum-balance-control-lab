"""Regression tests for the findings of the second independent review (release candidate 3)."""
import importlib.util
import json
import math

import numpy as np
import pytest

from cartpendulum import experiments as E
from cartpendulum import export, linear, metrics, model
from cartpendulum.config import ROOT, nominal
from cartpendulum.simulation import SINGULARITY, Pulse, simulate

DATA = ROOT / "site" / "data"


def stored(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("factor", [0, 1, 1000])
def test_transfer_function_poles_are_the_eigenvalues_of_the_selected_plant(factor):
    plant = nominal().scaled("gamma", factor)
    _, den = linear.position_tf(plant)
    A, _ = linear.state_space(plant)
    assert np.sort_complex(np.roots(den)) == pytest.approx(np.sort_complex(np.linalg.eigvals(A)), abs=1e-7)


def test_every_stored_identifier_follows_from_the_exported_json():
    count = 0
    for name in export.STUDIES:
        for run in stored(name).get("runs", []):
            assert E.run_id_of(E.configuration(run)) == run["run_id"], (name, run["label"])
            count += 1
    sweep, estimation = stored("threshold_sweep"), stored("estimation")
    for row in sweep["rows"]:
        assert E.run_id_of(E.sweep_row_configuration(sweep["configurations"], row)) == row["run_id"]
    for row in estimation["seed_spread"]:
        assert E.run_id_of(E.seed_configuration(estimation["seed_spread_configuration"], row["seed"])) == row["run_id"]
    assert count > 90 and len(sweep["rows"]) == 300 and len(estimation["seed_spread"]) == 10


def test_rounding_results_does_not_round_configurations():
    value = 0.0017453292519943296
    out = export.clean({"metric": value, "config": export.Exact(E.exported({"noise": value, "K": [value]}))})
    assert out["metric"] != value and out["config"]["noise"] == value
    assert out["config"]["K"] == [float(f"{value:.8g}")]


def observed(pulse, period=0.1):
    observer = E.build_observer({"sensors": "position+angle", "seed": 2026, "noise_std": [0.002, 0.0017]})
    return simulate(E.design()["LQR R=0.1"], x0=(0, 0.035, 0, 0), horizon=1.0, sample_period=period, observer=observer,
                    pulse=pulse)


def test_an_off_grid_zero_force_pulse_changes_neither_estimate_nor_motion():
    plain, split = observed(None), observed(Pulse(0.237, 0.04, 0.0))
    assert split.t == pytest.approx(plain.t)
    assert split.estimate == pytest.approx(plain.estimate, abs=1e-9)
    assert split.x == pytest.approx(plain.x, abs=1e-9)


def test_an_off_grid_push_reaches_the_estimate_only_at_the_next_sample():
    plain, pushed = observed(None), observed(Pulse(0.237, 0.04, 50.0))
    before = plain.t < 0.3 - 1e-9
    assert pushed.estimate[before] == pytest.approx(plain.estimate[before], abs=1e-9)
    assert np.abs(pushed.x[before] - plain.x[before]).max() > 1e-6


@pytest.mark.parametrize("angle", [math.pi / 2, math.pi / 2 - 5e-7, math.pi / 2 + 5e-7, -math.pi / 2, math.pi / 2 - 5e-4])
@pytest.mark.parametrize("sampling", [None, 0.1])
def test_a_start_at_or_near_ninety_degrees_stops_with_a_reason(angle, sampling):
    law = E.controllers.angle_only()
    trace = simulate(law, x0=(0, angle, 0, 0), horizon=1.0, sample_period=sampling, cap=150.0)
    result = metrics.evaluate(trace)
    assert trace.reason == result["status"] == SINGULARITY and trace.end == 0.0 and len(trace.t) == 1
    entry = export.clean(export.run_entry("x", trace, {"options": {}, "metrics": result}))
    text = json.dumps(entry, allow_nan=False)
    if abs(math.cos(angle)) < 1e-6:
        assert entry["trace"]["command_N"] == [None] and result["peak_command_N"] is None and result["rms_force_N"] is None
    else:
        assert result["peak_force_N"] == 150.0 and "null" not in json.dumps(entry["trace"])
    assert SINGULARITY in text


def outcome(start, horizon, force=50.0, x0=(0, 0, 0, 0), **kwargs):
    pulse = Pulse(start, 0.5, force)
    trace = simulate(E.design()["LQR R=0.1"], x0=x0, horizon=horizon, pulse=pulse, **kwargs)
    return metrics.evaluate(trace, pulse)


@pytest.mark.parametrize("start,horizon,force", [(30, 20, 50.0), (20, 20, 50.0), (1, 20, 0.0)])
def test_a_push_that_never_acts_is_never_a_recovery(start, horizon, force):
    m = outcome(start, horizon, force)
    assert m["disturbance_outcome"] == "not applied" and m["status"] == "push not applied"
    assert m["recovery_after_s"] is None and not m["recovered"]


def test_the_other_three_disturbance_outcomes():
    assert outcome(1, 60)["disturbance_outcome"] == "recovered"
    late = outcome(19.8, 20)
    assert late["disturbance_outcome"] == "not recovered" and late["recovery_after_s"] is None
    cut = outcome(1, 60, 400.0, rail=0.2)
    assert cut["disturbance_outcome"] == "run ended early" and cut["recovery_after_s"] is None and not cut["recovered"]


def recovery_module():
    spec = importlib.util.spec_from_file_location("recovery", ROOT / "validation" / "recovery.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_recovery_window_is_two_seconds_of_time_however_densely_sampled():
    stayed_inside = recovery_module().stayed_inside
    bands = np.ones(1)
    # dense at the end: the last 100 samples cover only 0.1 s, but the state was outside 1 s before the end
    times = np.r_[np.linspace(0, 9, 10), np.linspace(9.9, 10, 101)]
    states = np.where(np.isclose(times, 9.0), 5.0, 0.0)[:, None]
    assert np.all(np.abs(states[-100:]) <= bands) and not stayed_inside(times, states, bands)
    # sparse: an early excursion within the last 100 samples but outside the window does not count
    sparse = np.linspace(0, 50, 101)
    assert stayed_inside(sparse, np.where(sparse == 10.0, 5.0, 0.0)[:, None], bands)
    assert not stayed_inside([0.0, 1.0], [[0.0], [0.0]], bands)
