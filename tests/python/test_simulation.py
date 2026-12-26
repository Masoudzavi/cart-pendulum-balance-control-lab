import numpy as np
import pytest

from cartpendulum import controllers, linear, metrics, model, noise
from cartpendulum.config import load, nominal
from cartpendulum.simulation import ANGLE, HORIZON, RAIL, SINGULARITY, Observer, Pulse, simulate

P = nominal()
G = controllers.design_set()
TILT = np.deg2rad(30)


def stress(name, angle, cap, **kw):
    return simulate(G[name], x0=[0, np.deg2rad(angle), 0, 0], cap=cap, rail=2.5, angle_limit=TILT, **kw)


def test_solver_matches_the_analytic_linear_solution():
    A, B = linear.state_space(P)
    c = G["LQR R=0.01"]
    trace = simulate(c, reference=1.0, horizon=20, dynamics="linear")
    Ad, Bd = linear.discretize(A - np.outer(B, c.K), B * c.kr, 0.01)
    exact = [np.zeros(4)]
    for _ in range(2000):
        exact.append(Ad @ exact[-1] + Bd)
    assert np.max(np.abs(trace.x - np.array(exact))) < 1e-8


@pytest.mark.parametrize(
    "name, settle, peak",
    [("PP", 24.56, 3.573), ("LQR R=0.01", 25.26, 5.000), ("LQR R=0.09", 44.25, 1.667),
     ("LQR R=0.1", 45.43, 1.581), ("LQR R=0.2", 54.00, 1.118)],
)
def test_one_metre_step_benchmark(name, settle, peak):
    m = metrics.evaluate(simulate(G[name], reference=1.0, dynamics="linear"))
    assert m["settling_2pct_s"] == pytest.approx(settle, abs=0.011)
    assert m["peak_force_N"] == pytest.approx(peak, abs=6e-4)
    assert m["min_position_m"] < 0, "a right-half-plane zero makes the cart start the wrong way"


def test_settling_is_not_reported_for_a_stopped_or_short_run():
    assert metrics.evaluate(simulate(G["PP"], reference=1.0, horizon=10))["settling_2pct_s"] is None
    stopped = metrics.evaluate(simulate(G["PP"], reference=1.0, rail=0.5))
    assert stopped["status"] == RAIL and stopped["settling_2pct_s"] is None and not stopped["recovered"]


def test_flagship_rail_case_fails_without_ever_saturating():
    trace = stress("PP", 5, 100)
    m = metrics.evaluate(trace)
    assert trace.reason == RAIL and trace.end == pytest.approx(2.80826, abs=1e-5)
    assert abs(trace.x[-1, 0]) == pytest.approx(2.5, abs=1e-8)
    assert m["saturation_fraction"] == 0 and m["peak_command_N"] < 100
    free = metrics.evaluate(simulate(G["PP"], x0=[0, np.deg2rad(5), 0, 0]))
    assert free["max_cart_m"] == pytest.approx(3.763, abs=2e-3) and free["recovered"]


def test_force_limit_case_fails_only_with_the_lower_cap():
    low, high = stress("LQR R=0.1", 5, 100), stress("LQR R=0.1", 5, 200)
    assert low.reason == RAIL and metrics.evaluate(low)["saturation_fraction"] > 0.01
    assert metrics.evaluate(high)["status"] == "recovered"


@pytest.mark.parametrize("angle", [2, 5, 10])
def test_cap_below_the_reversal_force_cannot_recover(angle):
    theta0 = np.deg2rad(angle)
    limit = model.fall_reversal_force(theta0, P)
    for force, sign in ((0.999 * limit, 1), (1.001 * limit, -1)):
        assert np.sign(model.rhs([0, theta0, 0, 0], -force, P)[3]) == sign
    trace = stress("LQR R=0.01", angle, 0.999 * limit)
    assert trace.reason in (ANGLE, RAIL) and np.all(np.diff(np.abs(trace.x[:, 1])) >= -1e-12)


def test_excursion_between_solver_steps_is_detected():
    x0 = [0, np.deg2rad(5), 0, 0]
    free = simulate(G["LQR R=0.01"], x0=x0, horizon=20, output_step=0.001)
    peak = np.max(np.abs(free.x[:, 0]))
    for max_step in (0.05, 1.0):
        trace = simulate(G["LQR R=0.01"], x0=x0, horizon=20, rail=peak - 1e-7, max_step=max_step)
        assert trace.reason == RAIL and abs(trace.x[-1, 0]) == pytest.approx(peak - 1e-7, abs=1e-8)


def test_stop_time_is_converged():
    coarse = stress("LQR R=0.1", 5, 100)
    fine = stress("LQR R=0.1", 5, 100, rtol=1e-11, atol=1e-13, max_step=0.01)
    assert coarse.end == pytest.approx(fine.end, abs=1e-6)


def test_initially_violated_limit_stops_at_time_zero():
    trace = simulate(G["PP"], x0=[3, 0, 0, 0], rail=2.5)
    assert trace.reason == RAIL and len(trace.t) == 1 and trace.end == 0


def test_angle_only_drifts_while_the_angle_converges():
    trace = simulate(controllers.angle_only(), x0=[0, 0.2, 0, 0], horizon=10, rtol=1e-11, atol=1e-13)
    wn, zeta = 1.0, 0.7
    wd = wn * np.sqrt(1 - zeta**2)
    exact = 0.2 * np.exp(-zeta * wn * trace.t) * (np.cos(wd * trace.t) + zeta * wn / wd * np.sin(wd * trace.t))
    assert np.max(np.abs(trace.x[:, 1] - exact)) < 1e-8
    assert trace.x[-1, 0] == pytest.approx(-26.2531, abs=1e-4)
    assert trace.x[-1, 2] == pytest.approx(-2.7687, abs=1e-4)


def test_angle_only_stops_at_the_rail_and_at_the_decoupling_limit():
    bounded = simulate(controllers.angle_only(), x0=[0, 0.2, 0, 0], horizon=10, rail=2.5)
    assert bounded.reason == RAIL and bounded.end < 10
    steep = simulate(controllers.angle_only(), x0=[0, 1.45, 0, 1.0], horizon=5, cap=10)
    assert steep.reason == SINGULARITY and abs(np.cos(steep.x[-1, 1])) == pytest.approx(1e-3, abs=1e-6)


def test_pulse_is_external_and_not_clipped():
    pulse = Pulse(1.0, 0.5, 80.0)
    weak = simulate(G["LQR R=0.01"], horizon=10, cap=50, pulse=pulse)
    assert weak.disturbance.max() == 80 and np.abs(weak.applied).max() <= 50
    assert metrics.evaluate(weak, pulse)["max_angle_deg"] > 90, "a push above the cap overpowers the actuator"
    assert np.all(weak.x[weak.t <= 1.0] == 0)
    strong = simulate(G["LQR R=0.01"], horizon=70, cap=200, pulse=pulse)
    m = metrics.evaluate(strong, pulse)
    assert m["recovered"] and 0 < m["recovery_after_s"] < 68


def test_sampled_control_tends_to_continuous_control():
    x0 = [0, np.deg2rad(2), 0, 0]
    ideal = simulate(G["LQR R=0.1"], x0=x0, horizon=5)
    error = [np.max(np.abs(simulate(G["LQR R=0.1"], x0=x0, horizon=5, sample_period=h).x - ideal.x)) for h in (0.02, 0.01)]
    assert error[1] < 0.6 * error[0]


def test_noise_generator_is_seeded():
    a, b, c = noise.gaussian(1), noise.gaussian(1), noise.gaussian(2)
    first = [a() for _ in range(5000)]
    assert first == [b() for _ in range(5000)] and first[:5] != [c() for _ in range(5)]
    assert np.mean(first) == pytest.approx(0, abs=0.05) and np.std(first) == pytest.approx(1, abs=0.05)


def test_observer_converges_on_the_linear_model_without_noise():
    obs = Observer((0, 1), (-6, -7, -8, -9), (0.0, 0.0), 1)
    trace = simulate(G["LQR R=0.1"], x0=[0.3, 0.02, 0, 0], horizon=20, dynamics="linear", sample_period=0.01, observer=obs)
    assert np.max(np.abs(trace.x[-1] - trace.estimate[-1])) < 1e-8
    assert abs(trace.x[-1, 0]) < 0.2 * 0.3, "the slow cart pole has removed most of the offset"


def test_angle_sensor_alone_cannot_build_an_observer():
    with pytest.raises(ValueError, match="not observable"):
        Observer((1,), (-6, -7, -8, -9), (0.0,), 1).design(P, 0.01)


@pytest.mark.parametrize("kwargs", [{"horizon": 0}, {"cap": -1}, {"x0": [0, np.nan, 0, 0]}, {"dynamics": "other"}])
def test_invalid_settings_are_rejected(kwargs):
    with pytest.raises(ValueError):
        simulate(G["PP"], **kwargs)


def test_committed_parity_reference_matches_the_current_engine():
    import json

    from cartpendulum import parity
    from cartpendulum.config import ROOT

    stored = json.loads((ROOT / "site/data/parity.json").read_text(encoding="utf-8"))
    fresh = parity.reference()
    assert [c["id"] for c in stored["cases"]] == [c["id"] for c in fresh["cases"]]
    for old, new in zip(stored["cases"], fresh["cases"]):
        assert old["rows"] == new["rows"] and old["metrics"]["status"] == new["metrics"]["status"], old["id"]
        assert np.array(old["samples"]) == pytest.approx(np.array(new["samples"]), rel=1e-6, abs=1e-6), old["id"]
    for name, spec in fresh["design"]["controllers"].items():
        if spec["kind"] == "state":
            assert stored["design"]["controllers"][name]["K"] == pytest.approx(spec["K"], rel=1e-8), name
