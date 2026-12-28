"""Facts the laboratories display that are computed once, in Python."""
import numpy as np
from scipy import signal
from scipy.optimize import brentq

from . import controllers, linear, metrics, model
from .config import load, nominal
from .simulation import Observer, simulate


def angle_tf(p):
    """theta(s)/F(s) after cancelling the common factor s, highest power first."""
    _, den = linear.position_tf(p)
    return np.array([p.h, 0.0]) / p.mu, den[:-1]


def _roots(values):
    return [[float(r.real), float(r.imag)] for r in sorted(values, key=lambda r: (r.real, r.imag))]


def _tf(num, den):
    return {"num": [float(v) for v in num], "den": [float(v) for v in den],
            "zeros": _roots(np.roots(num)), "poles": _roots(np.roots(den))}


def modes(A) -> list:
    """Real modes of the upright model. Each vector is scaled to one radian, or one metre for the cart mode."""
    values, vectors = np.linalg.eig(A)
    order = np.argsort(values.real)[::-1]
    names = ("unstable", "cart position", "slow", "fast stable")
    out = []
    for name, i in zip(names, order):
        v = vectors[:, i].real
        v = v / (v[0] if name == "cart position" else v[1])
        out.append({"name": name, "eigenvalue": 0.0 if name == "cart position" else float(values[i].real), "vector": [float(x) for x in v]})
    return out


def equilibria(p) -> dict:
    """Eigenvalues at both equilibria, from central differences of the nonlinear right-hand side."""
    out = {}
    for name, angle in (("upright", 0.0), ("hanging", np.pi)):
        x0, step = np.array([0.0, angle, 0.0, 0.0]), 1e-6
        J = np.column_stack([(model.rhs(x0 + step * e, 0.0, p) - model.rhs(x0 - step * e, 0.0, p)) / (2 * step) for e in np.eye(4)])
        J = np.where(np.abs(J) < 1e-9, 0.0, J)
        out[name] = _roots(np.linalg.eigvals(J))
    return out


def placement_checks(A, B, p) -> list:
    """Gains and robustness limits for a few pole sets, computed with SciPy, for the browser engine to match."""
    out = []
    for s1, w1, s2, w2 in ((0.33, 0.66, 0.18, 0.18), (0.33, 0.66, 1.0, 0.5), (1.5, 1.0, 0.18, 0.18), (2.0, 1.0, 1.0, 0.5), (0.15, 0.3, 0.1, 0.1)):
        poles = np.array([-s1 + 1j * w1, -s1 - 1j * w1, -s2 + 1j * w2, -s2 - 1j * w2])
        K = signal.place_poles(A, B[:, None], poles).gain_matrix[0]
        law = controllers.StateFeedback("custom", tuple(map(float, K)), controllers.prefilter(A, B, K))
        run = metrics.evaluate(simulate(law, reference=1.0, horizon=70, angle_limit=float(np.deg2rad(30))))
        out.append({"pairs": [s1, w1, s2, w2], "K": list(law.K), "kr": law.kr, "settling_2pct_s": run["settling_2pct_s"],
                    "overshoot_pct": run["overshoot_pct"], "peak_force_N": run["peak_force_N"],
                    "mass_limit": _mass_limit(p, K), "period_limit": _period_limit(A, B, K)})
    return out


def _first_root(f, grid):
    for a, b in zip(grid[:-1], grid[1:]):
        if f(b) >= 0:
            return float(brentq(f, a, b, xtol=1e-10))
    return None


def _mass_limit(p, K):
    def abscissa(factor):
        A, B = linear.state_space(p.scaled("m", factor))
        return max(np.linalg.eigvals(A - np.outer(B, K)).real)

    return _first_root(abscissa, np.geomspace(1.0, 5.0, 400))


def _period_limit(A, B, K):
    return _first_root(lambda h: linear.sampled_spectral_radius(A, B, K, h) - 1, np.linspace(0.001, 3.0, 600))


def build() -> dict:
    p = nominal()
    A, B = linear.state_space(p)
    Ah, Bh = linear.historical_state_space(p)
    num_h, den_h = signal.ss2tf(Ah, Bh[:, None], linear.C_POSITION, [[0.0]])
    num_h = np.where(np.abs(num_h[0]) < 1e-12, 0.0, num_h[0])
    den_h = np.where(np.abs(den_h) < 1e-12, 0.0, den_h)
    sensors = {"position+angle": linear.C_BOTH, "position": linear.C_POSITION, "angle": linear.C_ANGLE}
    cfg = load("scenarios")["estimation"]
    observers = {}
    for name, index in (("position+angle", (0, 1)), ("position", (0,))):
        Ad, Bd, C, L = Observer(index, tuple(cfg["observer_poles_s"]), (0,) * len(index), 0).design(p, cfg["sample_period_s"])
        observers[name] = {"sample_period_s": cfg["sample_period_s"], "sensors": list(index),
                           "Ad": Ad.tolist(), "Bd": Bd.tolist(), "C": C.tolist(), "L": L.tolist()}
    return {
        "open_loop_poles": _roots(np.linalg.eigvals(A)),
        "modes": modes(A),
        "placement_checks": placement_checks(A, B, p),
        "equilibria": equilibria(p),
        "historical_poles": _roots(np.linalg.eigvals(Ah)),
        "tf": {"position": _tf(*linear.position_tf(p)), "angle": _tf(*angle_tf(p)),
               "historical position": _tf(np.trim_zeros(num_h, "f"), den_h)},
        "closed_loop_poles": {n: _roots(np.linalg.eigvals(A - np.outer(B, c.K)))
                              for n, c in controllers.design_set().items()},
        "controllability_rank": linear.rank(linear.controllability_matrix(A, B)),
        "sensors": {n: {"rank": linear.rank(linear.observability_matrix(A, C)),
                        "unobservable_modes": _roots(linear.pbh_unobservable_modes(A, C))} for n, C in sensors.items()},
        "observers": observers,
        "sensitivity_bound": linear.sensitivity_lower_bound(p),
    }
