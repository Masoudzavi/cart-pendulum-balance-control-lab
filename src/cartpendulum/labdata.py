"""Facts the laboratories display that are computed once, in Python."""
import numpy as np
from scipy import signal

from . import controllers, linear, model
from .config import load, nominal
from .simulation import Observer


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
