import numpy as np
import pytest

from cartpendulum import controllers, linear, model
from cartpendulum.config import Plant, nominal

P = nominal()
A, B = linear.state_space(P)
RNG = np.random.default_rng(7)
STATES = [RNG.uniform([-2, -3.1, -3, -3], [2, 3.1, 3, 3]) for _ in range(40)]


def central(f, x0, step=1e-6):
    return np.column_stack([(f(x0 + e) - f(x0 - e)) / (2 * step) for e in np.eye(len(x0)) * step])


def test_equations_of_motion_match_lagrangian_by_finite_difference():
    """Derives the accelerations again from kinetic and potential energy of the centre of mass."""

    def kinetic(theta, v, w):
        vx = v - P.l * np.cos(theta) * w
        vy = -P.l * np.sin(theta) * w
        return 0.5 * P.M * v * v + 0.5 * P.m * (vx * vx + vy * vy) + 0.5 * P.J * w * w

    e = 1e-4
    for x in STATES[:10]:
        _, theta, v, w = x
        force = 17.0
        dx = model.rhs(x, force, P)

        def momentum(t):
            th, vv, ww = theta + w * t, v + dx[2] * t, w + dx[3] * t
            return np.array(
                [
                    (kinetic(th, vv + e, ww) - kinetic(th, vv - e, ww)) / (2 * e),
                    (kinetic(th, vv, ww + e) - kinetic(th, vv, ww - e)) / (2 * e),
                ]
            )

        lhs = (momentum(e) - momentum(-e)) / (2 * e)
        dT = (kinetic(theta + e, v, w) - kinetic(theta - e, v, w)) / (2 * e)
        dV = -P.m * P.g * P.l * np.sin(theta)
        expected = [force - P.c * v, dT - dV - P.gamma * w]
        assert lhs == pytest.approx(expected, rel=1e-4, abs=1e-3)


@pytest.mark.parametrize("x", STATES)
def test_energy_balance(x):
    force = 12.0
    dx = model.rhs(x, force, P)
    e = 1e-6
    rate = (model.energy(x + e * dx, P) - model.energy(x - e * dx, P)) / (2 * e)
    assert rate == pytest.approx(force * x[2] - P.c * x[2] ** 2 - P.gamma * x[3] ** 2, abs=1e-4)


@pytest.mark.parametrize("theta", np.linspace(-np.pi, np.pi, 13))
def test_mass_matrix_positive_definite_everywhere(theta):
    assert np.all(np.linalg.eigvalsh(model.mass_matrix(theta, P)) > 0)


def test_corrected_linearisation_matches_the_nonlinear_model():
    assert central(lambda x: model.rhs(x, 0.0, P), np.zeros(4)) == pytest.approx(A, abs=1e-8)
    assert central(lambda u: model.rhs(np.zeros(4), u[0], P), np.zeros(1))[:, 0] == pytest.approx(B, abs=1e-10)


def test_historical_matrix_does_not_match_the_nonlinear_model():
    hist, _ = linear.historical_state_space(P)
    assert np.max(abs(central(lambda x: model.rhs(x, 0.0, P), np.zeros(4)) - hist)) > 1e-4


def test_historical_model_reproduces_recorded_matlab_output():
    """Values printed by the original live script, to its displayed precision."""
    hist, b = linear.historical_state_space(P)
    assert np.sort(np.linalg.eigvals(hist).real) == pytest.approx([-2.6830, -0.0026, 0, 2.6836], abs=5e-5)
    assert np.poly(hist) == pytest.approx([1, 0.001929, -7.2, -0.01845, 0], rel=3e-4, abs=1e-9)
    num = np.poly(hist - np.outer(b, linear.C_POSITION[0])) - np.poly(hist)
    assert num[2:] == pytest.approx([0.01837, 2.353e-06, -0.08], rel=3e-4)


def test_poles_zeros_and_sensitivity_bound():
    assert np.sort(np.linalg.eigvals(A).real) == pytest.approx([-2.683690, -0.001111, 0, 2.682873], abs=5e-7)
    num, den = linear.position_tf(P)
    assert np.sort(np.roots(num).real) == pytest.approx([-2.087025, 2.086969], abs=5e-7)
    assert np.poly(A) == pytest.approx(den, abs=1e-12)
    assert linear.sensitivity_lower_bound(P) == pytest.approx(8.0044, abs=5e-5)


def test_transfer_function_equals_state_space_response():
    for omega in (0.01, 0.5, 2.0, 30.0):
        direct = (linear.C_POSITION @ np.linalg.solve(1j * omega * np.eye(4) - A, B))[0]
        assert linear.frequency_response(P, omega) == pytest.approx(direct, rel=1e-10)


def test_phase_is_set_by_the_slow_pole_not_the_mirrored_zeros():
    phase = lambda w: np.degrees(np.angle(linear.frequency_response(P, w)))
    assert phase(1e-4) == pytest.approx(-95.14, abs=0.05)
    for omega in (1.0, 2.087, 10.0):
        assert abs(phase(omega)) == pytest.approx(180, abs=0.1)


def test_reachability_and_observability():
    assert linear.rank(linear.controllability_matrix(A, B)) == 4
    assert linear.rank(linear.observability_matrix(A, linear.C_POSITION)) == 4
    assert linear.rank(linear.observability_matrix(A, linear.C_ANGLE)) == 3
    modes = linear.pbh_unobservable_modes(A, linear.C_ANGLE)
    assert len(modes) == 1 and abs(modes[0]) < 1e-9, "angle sensing loses exactly the cart translation"
    assert linear.pbh_unobservable_modes(A, linear.C_POSITION) == []


def test_frictionless_controllability_determinant():
    p = Plant(P.M, P.m, P.J, P.l, 0.0, 0.0, P.g)
    a, b = linear.state_space(p)
    assert np.linalg.det(linear.controllability_matrix(a, b)) == pytest.approx(-(p.g**2) * p.h**4 / p.mu**4, rel=1e-9)


def test_virtual_output_zeros():
    assert max(linear.output_zeros(0, P).real) == pytest.approx(2.086969, abs=5e-7)
    assert linear.output_zeros(P.Jt / P.h, P) == pytest.approx([P.h * P.g / P.gamma])
    far = linear.output_zeros(3.0, P)
    assert np.all(far.real > 0) and np.max(abs(far.imag)) == pytest.approx(3.6148, abs=1e-4)


@pytest.mark.parametrize("name", ["LQR R=0.01", "LQR R=0.09", "LQR R=0.1", "LQR R=0.2"])
def test_lqr_residual_symmetry_and_stability(name):
    R = float(name.split("=")[1])
    K, S, residual = controllers.riccati(A, B, controllers.state_weight(), R)
    assert residual < 1e-6
    assert S == pytest.approx(S.T, rel=1e-9) and np.all(np.linalg.eigvalsh(S) > 0)
    assert np.all(np.linalg.eigvals(A - np.outer(B, K)).real < 0)
    assert controllers.design_set()[name].K == pytest.approx(K)


def test_pole_placement_and_prefilter():
    pp = controllers.design_set()["PP"]
    closed = A - np.outer(B, pp.K)
    assert np.sort_complex(np.linalg.eigvals(closed)) == pytest.approx(np.sort_complex(controllers.required_poles()), abs=1e-8)
    assert (linear.C_POSITION @ np.linalg.solve(closed, -B * pp.kr))[0] == pytest.approx(1.0)


def test_angle_only_law_gives_the_requested_acceleration_on_the_coupled_plant():
    law = controllers.angle_only()
    for x in STATES:
        if abs(np.cos(x[1])) > 0.1:
            assert model.rhs(x, law.force(x), P)[3] == pytest.approx(law.target(x), abs=1e-8)
    assert law.force([0, 0.2, 0, 0]) == pytest.approx(-204.4329, abs=1e-4)


def test_original_angle_formula_is_a_cart_acceleration_command():
    """Tier H: the original expression equals m * p'' of the exact solution, not the cart force."""
    x = np.array([0, 0.2, 0, 0.0])
    law = controllers.angle_only()
    legacy = P.Jt / (P.l * np.cos(0.2)) * (law.target(x) - P.m * P.g * P.l / P.Jt * np.sin(0.2))
    cart_acceleration = model.rhs(x, law.force(x), P)[2]
    assert legacy == pytest.approx(P.m * cart_acceleration)
    assert model.rhs(x, legacy, P)[3] != pytest.approx(law.target(x), abs=0.01)
