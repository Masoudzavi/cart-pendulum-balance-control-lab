"""Equations, linear model, gains, poles, zeros and ranks against the stored design data."""
import numpy as np
from common import FAILURES, Q, check, gains, numeric, stored

f, A, B = numeric()
design, lab = stored("design"), stored("lab")
check(np.allclose(A, design["A"], rtol=1e-6, atol=1e-9), "linear matrix A matches the stored one")
check(np.allclose(B, design["B"], rtol=1e-6), "input vector B matches")
check(A[2, 3] < 0 and A[3, 2] < 0, "both cross-damping entries are negative")
poles = np.sort(np.linalg.eigvals(A).real)
check(np.allclose(poles, [p[0] for p in lab["open_loop_poles"]], rtol=1e-6, atol=1e-9), f"open-loop poles {poles.round(6)}")
own = gains()
for name, K in own.items():
    check(np.allclose(K, design["controllers"][name]["K"], rtol=1e-5), f"gain of {name}")
    check(max(np.linalg.eigvals(A - np.outer(B, K)).real) < 0, f"{name} stabilises the linear model")
for R in (0.01, 0.09, 0.1, 0.2):  # second route: stable subspace of the Hamiltonian
    H = np.block([[A, -np.outer(B, B) / R], [-Q, -A.T]])
    w, v = np.linalg.eig(H)
    basis = v[:, w.real < 0]
    K = B @ np.real(basis[4:] @ np.linalg.inv(basis[:4])) / R
    check(np.allclose(K, own[f"LQR R={R:g}"], rtol=1e-8), f"Riccati solution for R = {R} by two methods")
# transfer function p/F from the state space, and its zeros
for s in (0.5 + 1j, 3j, -4.0):
    value = np.linalg.solve(s * np.eye(4) - A, B)[0]
    tf = lab["tf"]["position"]
    check(np.isclose(np.polyval(tf["num"], s) / np.polyval(tf["den"], s), value, rtol=1e-5), f"position transfer function at s = {s}")
zero = max(np.roots([180, 0.01, -784]).real)  # J + m l^2, gamma, -m l g
check(np.isclose(zero, max(z[0] for z in lab["tf"]["position"]["zeros"]), rtol=2e-6), f"right-half-plane zero {zero:.6f}")
ctrb = np.column_stack([np.linalg.matrix_power(A, k) @ B for k in range(4)])
check(np.linalg.matrix_rank(ctrb) == 4, "controllable")
for name, C, rank in (("position", [[1, 0, 0, 0]], 4), ("angle", [[0, 1, 0, 0]], 3)):
    obs = np.vstack([np.array(C) @ np.linalg.matrix_power(A, k) for k in range(4)])
    check(np.linalg.matrix_rank(obs, tol=1e-9) == rank, f"observability rank with {name} only is {rank}")
raise SystemExit(f"{len(FAILURES)} failure(s)" if FAILURES else 0)
