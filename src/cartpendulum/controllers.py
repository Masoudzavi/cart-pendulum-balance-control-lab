from dataclasses import dataclass

import numpy as np
from scipy import linalg, signal

from . import linear
from .config import Plant, load, nominal


class DomainError(ValueError):
    pass


@dataclass(frozen=True)
class StateFeedback:
    """F = kr * reference - K x."""

    name: str
    K: tuple
    kr: float
    kind: str = "state"

    def force(self, x, reference=0.0):
        return self.kr * reference - float(np.dot(self.K, x))

    def as_dict(self):
        return {"name": self.name, "kind": self.kind, "K": list(self.K), "kr": self.kr}


@dataclass(frozen=True)
class AngleOnly:
    """Exact input-output linearisation of the angle: theta'' = -wn^2 theta - 2 zeta wn omega."""

    plant: Plant
    wn: float = 1.0
    zeta: float = 0.7
    name: str = "Angle-only"
    kind: str = "iol"

    def target(self, x):
        return -self.wn**2 * x[1] - 2 * self.zeta * self.wn * x[3]

    def force(self, x, reference=0.0):
        p = self.plant
        _, theta, v, w = x
        co, si = np.cos(theta), np.sin(theta)
        if abs(co) < 1e-6:
            raise DomainError("angle decoupling singularity: cos(theta) = 0")
        det = p.Mt * p.Jt - (p.h * co) ** 2
        return (det * self.target(x) - p.Mt * (p.h * p.g * si - p.gamma * w)) / (p.h * co) + p.c * v + p.h * si * w * w

    def as_dict(self):
        return {"name": self.name, "kind": self.kind, "wn": self.wn, "zeta": self.zeta, "design_plant": self.plant.as_dict()}


def state_weight() -> np.ndarray:
    s = load("controllers")["lqr_state_scales"]
    scales = [s["p_m"], np.deg2rad(s["theta_deg"]), s["v_m_s"], s["omega_rad_s"]]
    return np.diag([1 / v**2 for v in scales])


def riccati(A, B, Q, R: float):
    """Returns (K, P, relative residual) for the continuous LQR problem."""
    P = linalg.solve_continuous_are(A, B[:, None], Q, np.array([[R]]))
    K = B @ P / R
    residual = A.T @ P + P @ A - np.outer(P @ B, K) + Q
    return K, P, float(np.linalg.norm(residual) / np.linalg.norm(Q))


def prefilter(A, B, K) -> float:
    """Gain giving unit DC gain from reference to cart position. This is not integral action."""
    return float(-1 / np.linalg.solve(A - np.outer(B, K), B)[0])


def required_poles():
    return np.array([complex(a, b) for a, b in load("controllers")["pole_placement"]])


def design_set(p: Plant | None = None, historical: bool = False) -> dict:
    """The pole placement design and every LQR preset, keyed by name."""
    p = p or nominal()
    A, B = (linear.historical_state_space if historical else linear.state_space)(p)
    gains = {"PP": signal.place_poles(A, B[:, None], required_poles()).gain_matrix[0]}
    for R in load("controllers")["lqr_R"]:
        gains[f"LQR R={R:g}"] = riccati(A, B, state_weight(), R)[0]
    return {n: StateFeedback(n, tuple(map(float, K)), prefilter(A, B, K)) for n, K in gains.items()}


def angle_only(p: Plant | None = None) -> AngleOnly:
    c = load("controllers")["angle_only"]
    return AngleOnly(p or nominal(), c["wn_rad_s"], c["zeta"])
