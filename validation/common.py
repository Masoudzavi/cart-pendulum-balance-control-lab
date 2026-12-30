"""The model, derived from scratch. Nothing in this folder imports the project it checks.

The physical parameters and the design targets below are restated here, not read from the project.
Only the stored results in site/data are read, to be compared with.
"""
import json
from pathlib import Path

import numpy as np
import sympy as sp
from scipy.linalg import solve_continuous_are
from scipy.signal import place_poles

from recovery import stayed_inside  # noqa: F401  (used by check_studies.py)

DATA = Path(__file__).resolve().parents[1] / "site" / "data"
NOMINAL = dict(M=10.0, m=80.0, J=100.0, l=1.0, c=0.1, gamma=0.01, g=9.8)
POLES = [-0.33 + 0.66j, -0.33 - 0.66j, -0.18 + 0.18j, -0.18 - 0.18j]
Q = np.diag([1 / 2.0**2, 1 / np.deg2rad(10) ** 2, 1.0, 1.0])
FAILURES = []


def check(condition, message):
    print(("  ok    " if condition else "  FAIL  ") + message)
    if not condition:
        FAILURES.append(message)


def stored(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def lagrangian():
    """Accelerations from the energies, by Euler-Lagrange. Returns a symbolic state derivative."""
    t, M, m, J, length, c, g, gamma, F = sp.symbols("t M m J l c g gamma F")
    p, q = sp.Function("p")(t), sp.Function("q")(t)
    xc, yc = p - length * sp.sin(q), length * sp.cos(q)  # centre of mass, angle counter-clockwise from upright
    kinetic = M * p.diff(t) ** 2 / 2 + m * (xc.diff(t) ** 2 + yc.diff(t) ** 2) / 2 + J * q.diff(t) ** 2 / 2
    L = kinetic - m * g * yc
    e1 = sp.diff(sp.diff(L, p.diff(t)), t) - sp.diff(L, p) - (F - c * p.diff(t))
    e2 = sp.diff(sp.diff(L, q.diff(t)), t) - sp.diff(L, q) + gamma * q.diff(t)
    x1, x2, x3, x4, a, b = sp.symbols("x1 x2 x3 x4 a b")
    swaps = [(p.diff(t, 2), a), (q.diff(t, 2), b), (p.diff(t), x3), (q.diff(t), x4), (q, x2), (p, x1)]
    solution = sp.solve([sp.simplify(e1.subs(swaps)), sp.simplify(e2.subs(swaps))], [a, b], dict=True)[0]
    derivative = sp.Matrix([x3, x4, solution[a], solution[b]])
    return derivative, (x1, x2, x3, x4), F, dict(M=M, m=m, J=J, l=length, c=c, g=g, gamma=gamma)


_DERIVED = None


def derived():
    global _DERIVED
    if _DERIVED is None:
        _DERIVED = lagrangian()
    return _DERIVED


def numeric(parameters=NOMINAL):
    """(acceleration function, A, B) for a parameter set."""
    f, state, force, symbols = derived()
    values = {symbols[k]: v for k, v in parameters.items()}
    f_num = f.subs(values)
    function = sp.lambdify((*state, force), f_num, "numpy")
    upright = {**{s: 0 for s in state}, force: 0}
    A = np.array(f_num.jacobian(list(state)).subs(upright), float)
    B = np.array(f_num.diff(force).subs(upright), float).ravel()
    return (lambda x, u: np.array(function(*x, u), float).ravel()), A, B


def gains():
    _, A, B = numeric()
    out = {"PP": place_poles(A, B[:, None], POLES).gain_matrix[0]}
    for R in (0.01, 0.09, 0.1, 0.2):
        P = solve_continuous_are(A, B[:, None], Q, [[R]])
        out[f"LQR R={R:g}"] = B @ P / R
    return out
