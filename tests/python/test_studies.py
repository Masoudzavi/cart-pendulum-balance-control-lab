"""Each published study result is checked against a calculation that does not use the same code path."""
import numpy as np
import pytest
from scipy.linalg import expm

from cartpendulum import experiments as E
from cartpendulum import linear, model
from cartpendulum.config import nominal
from cartpendulum.simulation import ANGLE, DIVERGED, HORIZON, RAIL, SINGULARITY, simulate

P = nominal()
A, B = linear.state_space(P)


def test_twenty_newton_push_exceeds_the_rail_for_pole_placement_only():
    """Independent linear response: state just after the pulse from the matrix exponential."""
    peaks = {}
    for name in ("PP", "LQR R=0.01"):
        K = np.array(E.design()[name].K)
        closed = A - np.outer(B, K)
        x = np.linalg.solve(closed, (expm(closed * 0.5) - np.eye(4)) @ (B * 20.0))
        step, peak = expm(closed * 0.01), 0.0
        for _ in range(7000):
            x = step @ x
            peak = max(peak, abs(x[0]))
        peaks[name] = peak
    assert peaks["PP"] > 2.5 > 10 * peaks["LQR R=0.01"]


@pytest.mark.parametrize("name", ["PP", "LQR R=0.01", "LQR R=0.1"])
def test_critical_sampling_period_separates_decay_from_growth(name):
    critical = E.critical_sampling_period(name)
    law = E.design()[name]
    for factor, grows in ((0.95, False), (1.05, True)):
        trace = simulate(law, x0=[0, 1e-3, 0, 0], horizon=60, dynamics="linear", sample_period=factor * critical)
        if trace.reason == DIVERGED:  # grew so fast that the run was stopped early
            assert grows
            continue
        assert trace.end == pytest.approx(60)
        late, early = (np.max(np.abs(trace.x[m, 1])) for m in (trace.t > 50, (trace.t > 20) & (trace.t < 30)))
        assert (late > early) == grows


@pytest.mark.parametrize("name, parameter", [("PP", "m"), ("PP", "M"), ("PP", "J"), ("LQR R=0.01", "m"), ("LQR R=0.1", "m")])
def test_mass_mismatch_boundary_holds_on_the_nonlinear_plant(name, parameter):
    _, upper = E.stable_factor_range(name, parameter, 0.2, 5.0)
    for factor, grows in ((upper * 0.97, False), (upper * 1.03, True)):
        trace = simulate(E.design()[name], x0=[0, 1e-6, 0, 0], horizon=150, plant=P.scaled(parameter, factor), max_step=0.1)
        late, early = (np.max(np.abs(trace.x[m, 1])) for m in (trace.t > 120, (trace.t > 30) & (trace.t < 60)))
        assert (late > early) == grows, (factor, early, late)


def test_output_feedback_matches_the_augmented_linear_recursion():
    spec = E.estimation_options(noisy=False)
    observer = E.build_observer(spec)
    Ad, Bd, C, L = observer.design(P, 0.01)
    K = np.array(E.design()["LQR R=0.1"].K)
    x, est = np.array([0, np.deg2rad(2), 0, 0.0]), np.zeros(4)
    states = [x]
    for _ in range(1000):
        u = -K @ est
        x, est = Ad @ x + Bd * u, Ad @ est + Bd * u + L @ (C @ x - C @ est)
        states.append(x)
    trace = simulate(E.design()["LQR R=0.1"], x0=states[0], horizon=10, dynamics="linear", sample_period=0.01, observer=observer)
    assert trace.x == pytest.approx(np.array(states), abs=1e-7)


def test_observer_poles_are_where_requested():
    for sensors in ("position+angle", "position"):
        Ad, _, C, L = E.build_observer(E.estimation_options(sensors)).design(P, 0.01)
        assert np.sort(np.linalg.eigvals(Ad - L @ C).real) == pytest.approx(np.sort(np.exp(np.array([-6, -7, -8, -9]) * 0.01)), abs=1e-6)


def test_noise_costs_more_with_the_position_sensor_alone():
    runs = dict(E.estimation())
    both, single = runs["observer, sensor noise"][1], runs["position sensor only, noise"][1]
    assert single["metrics"]["rms_force_N"] > 2 * both["metrics"]["rms_force_N"]
    assert all(s > b for s, b in zip(single["estimation_rms"], both["estimation_rms"]))


def test_bounded_angle_only_runs_end_at_a_limit():
    runs = {label: record["metrics"]["reason"] for label, (_, record) in E.angle_only()}
    assert runs == {"ideal unlimited": HORIZON, "rail bounded": RAIL, "rail and 150 N bounded": SINGULARITY}


def test_threshold_sweep_never_recovers_below_the_reversal_force():
    for angle, cap in ((3, 40), (6, 80), (10, 140)):
        assert cap < model.fall_reversal_force(np.deg2rad(angle), P)
        _, record = E.execute("LQR R=0.01", {"x0": [0, np.deg2rad(angle), 0, 0], "cap": float(cap), "rail": 2.5,
                                             "angle_limit": np.deg2rad(30), "horizon": 70.0})
        assert record["metrics"]["reason"] in (ANGLE, RAIL)


def test_run_id_follows_the_configuration():
    options = {"reference": 1.0, "horizon": 1.0}
    a, b = E.execute("PP", options)[1], E.execute("PP", options)[1]
    c = E.execute("PP", {**options, "reference": 1.1})[1]
    assert a["run_id"] == b["run_id"] != c["run_id"]


def test_transfer_functions_shown_in_the_labs_match_the_state_space_model():
    from cartpendulum import labdata

    data = labdata.build()
    for s in (0.3 + 1j, 2.5j, -4.0 + 0j):
        response = np.linalg.solve(s * np.eye(4) - A, B)
        for name, index in (("position", 0), ("angle", 1)):
            tf = data["tf"][name]
            assert np.polyval(tf["num"], s) / np.polyval(tf["den"], s) == pytest.approx(response[index], rel=1e-9)
    assert data["sensors"]["angle"]["rank"] == 3 and data["sensors"]["position"]["rank"] == 4


def test_run_id_rounds_computed_gains_and_nothing_else():
    config = {"controller": {"K": [1.2345678912345, -986.73812345678], "kr": 0.5}, "options": {"cap": 100.0, "x0": [0.0, 0.087]}}
    same = {"controller": {"K": [v * (1 + 1e-13) for v in config["controller"]["K"]], "kr": 0.5}, "options": {"cap": 100, "x0": [0, 0.087]}}
    assert E.run_id_of(config) == E.run_id_of(same)
    for options in ({"cap": 100.0 + 1e-9, "x0": [0.0, 0.087]}, {"cap": 100.0, "x0": [0.0, 0.087 + 1e-12]}):
        assert E.run_id_of({**config, "options": options}) != E.run_id_of(config)
    assert E.run_id_of({**config, "controller": {"K": [1.2346, -986.73812345678], "kr": 0.5}}) != E.run_id_of(config)


def test_the_claims_about_first_motion():
    """No wrong way without a controller; wrong way with one; gone for a point above 2.25 m."""
    Ad, Bd = linear.discretize(A, B, 0.01)
    x = np.zeros(4)
    for _ in range(2000):
        x = Ad @ x + Bd * 10.0
        assert x[0] >= 0
    K = np.array(E.design()["LQR R=0.01"].K)
    trace = simulate(E.design()["LQR R=0.01"], reference=1.0, horizon=15, dynamics="linear")
    assert trace.x[:, 0].min() < -1e-3 and K[0] < 0
    assert (trace.x[:, 0] - 2.5 * trace.x[:, 1]).min() >= -1e-12


def test_a_correctly_started_noise_free_observer_is_plain_state_feedback():
    runs = dict(E.estimation())
    measured = runs["measured state"][0]
    matched, record = runs["observer, no noise, estimate started at the true angle"]
    zero = runs["observer, no noise"][0]
    assert matched.x == pytest.approx(measured.x, abs=1e-3)  # it predicts with the linear model
    assert np.abs(zero.x[:, 0]).max() < 0.25 * np.abs(measured.x[:, 0]).max()
    assert record["observer"]["initial_estimate"][1] == pytest.approx(np.deg2rad(2))
