"""Exact coupled mechanics:

    [[Mt, -h cos th], [-h cos th, Jt]] [p'', th''] = [F - c v - h sin th w^2, h g sin th - gamma w]
"""
import numpy as np

from .config import Plant


def mass_matrix(theta: float, p: Plant) -> np.ndarray:
    off = -p.h * np.cos(theta)
    return np.array([[p.Mt, off], [off, p.Jt]])


def rhs(x, force: float, p: Plant) -> np.ndarray:
    """State derivative. `force` is the total external force on the cart."""
    _, theta, v, w = x
    co, si = np.cos(theta), np.sin(theta)
    det = p.Mt * p.Jt - (p.h * co) ** 2
    f = force - p.c * v - p.h * si * w * w
    k = p.h * p.g * si - p.gamma * w
    return np.array([v, w, (p.Jt * f + p.h * co * k) / det, (p.h * co * f + p.Mt * k) / det])


def energy(x, p: Plant) -> float:
    _, theta, v, w = x
    return 0.5 * p.Mt * v * v - p.h * np.cos(theta) * v * w + 0.5 * p.Jt * w * w + p.h * p.g * np.cos(theta)


def fall_reversal_force(theta0: float, p: Plant) -> float:
    """|F| must exceed this to give theta'' the sign opposite to theta0 when starting at rest."""
    return p.Mt * p.g * abs(np.tan(theta0))
