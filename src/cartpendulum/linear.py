"""Upright linearisation, its structure, and the historical variant kept separate."""
import numpy as np
from scipy.linalg import expm

from .config import Plant

C_POSITION = np.array([[1.0, 0, 0, 0]])
C_ANGLE = np.array([[0, 1.0, 0, 0]])
C_BOTH = np.vstack([C_POSITION, C_ANGLE])


def state_space(p: Plant):
    """Corrected model (tier C): both cross-damping terms are negative."""
    mu = p.mu
    A = np.array(
        [
            [0, 0, 1, 0],
            [0, 0, 0, 1],
            [0, p.h**2 * p.g / mu, -p.c * p.Jt / mu, -p.gamma * p.h / mu],
            [0, p.Mt * p.h * p.g / mu, -p.c * p.h / mu, -p.gamma * p.Mt / mu],
        ]
    )
    B = np.array([0, 0, p.Jt / mu, p.h / mu])
    return A, B


def historical_state_space(p: Plant):
    """Tier H: the matrix as written in the original scripts (positive cross-damping terms)."""
    A, B = state_space(p)
    A[2, 3], A[3, 2] = -A[2, 3], -A[3, 2]
    return A, B


def position_tf(p: Plant):
    """p(s)/F(s) coefficients, highest power first, derived from the corrected equations."""
    num = np.array([p.Jt, p.gamma, -p.h * p.g])
    den = np.array(
        [p.mu, p.gamma * p.Mt + p.c * p.Jt, p.c * p.gamma - p.Mt * p.h * p.g, -p.c * p.h * p.g, 0.0]
    )
    return num / p.mu, den / p.mu


def output_zeros(r: float, p: Plant) -> np.ndarray:
    """Finite zeros of the output y = p - r sin(theta), linearised."""
    return np.roots(np.trim_zeros([p.Jt - p.h * r, p.gamma, -p.h * p.g], "f"))


def controllability_matrix(A, B):
    return np.column_stack([np.linalg.matrix_power(A, k) @ B for k in range(len(A))])


def observability_matrix(A, C):
    return np.vstack([C @ np.linalg.matrix_power(A, k) for k in range(len(A))])


def rank(matrix, rtol: float = 1e-10) -> int:
    s = np.linalg.svd(matrix, compute_uv=False)
    return int(np.sum(s > rtol * s[0]))


def pbh_unobservable_modes(A, C, rtol: float = 1e-9):
    """Eigenvalues of A at which [sI - A; C] loses rank."""
    bad = []
    for s in np.linalg.eigvals(A):
        sv = np.linalg.svd(np.vstack([s * np.eye(len(A)) - A, C]), compute_uv=False)
        if sv[-1] < rtol * sv[0]:
            bad.append(complex(s))
    return bad


def sensitivity_lower_bound(p: Plant) -> float:
    """(p+z)/|p-z| for the single-input, position-output loop only."""
    num, den = position_tf(p)
    pole = max(np.roots(den).real)
    zero = max(np.roots(num).real)
    return float((pole + zero) / abs(pole - zero))


def frequency_response(p: Plant, omega):
    num, den = position_tf(p)
    s = 1j * np.asarray(omega, float)
    return np.polyval(num, s) / np.polyval(den, s)


def discretize(A, B, period: float):
    """Exact zero-order-hold discretisation."""
    n = len(A)
    Z = np.zeros((n + 1, n + 1))
    Z[:n, :n], Z[:n, n] = A, B
    E = expm(Z * period)
    return E[:n, :n], E[:n, n]


def sampled_spectral_radius(A, B, K, period: float) -> float:
    Ad, Bd = discretize(A, B, period)
    return float(max(abs(np.linalg.eigvals(Ad - np.outer(Bd, K)))))
