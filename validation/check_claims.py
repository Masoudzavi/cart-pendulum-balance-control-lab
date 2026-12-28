"""Statements the site makes in words, tested with this folder's own model."""
import numpy as np
from common import FAILURES, NOMINAL, check, gains, numeric
from scipy.integrate import solve_ivp
from scipy.linalg import expm

f, A, B = numeric()
K = gains()
rate = max(np.linalg.eigvals(A).real)

# the first doubling from rest is slow, later ones take ln 2 / rate
sol = solve_ivp(lambda t, x: f(x, 0.0), (0, 2.5), [0, np.deg2rad(0.1), 0, 0], rtol=1e-10, atol=1e-13, dense_output=True)
t = np.linspace(0, 2.5, 25001)
angle = np.rad2deg(sol.sol(t)[1])
times = [t[np.argmax(angle >= 0.1 * 2**k)] for k in range(1, 6)]
check(abs(times[0] - np.arccosh(2) / rate) < 5e-3 and np.allclose(np.diff(times)[1:], np.log(2) / rate, atol=6e-3),
      f"doubling times {np.round(np.diff([0, *times]), 3)} s")


def linear(Acl, b, horizon, step=0.005):
    E = expm(np.block([[Acl, b[:, None]], [np.zeros((1, 5))]]) * step)
    x, out = np.zeros(4), [np.zeros(4)]
    for _ in range(int(horizon / step)):
        x = E[:4, :4] @ x + E[:4, 4]
        out.append(x)
    return np.array(out)


check(linear(A, B * 10.0, 20)[:, 0].min() >= 0, "a constant push to the right never moves the cart left without a controller")
k = K["LQR R=0.01"]
closed = linear(A - np.outer(B, k), B * k[0], 30)
check(closed[:, 0].min() < -1e-3, "with a stabilising loop, a move to the right starts to the left")
check((closed[:, 0] - 2.5 * closed[:, 1]).min() >= -1e-12, "a point 2.5 m up does not move the wrong way first")

# below (M + m) g tan(theta0) even the hardest push cannot turn the fall around within 30 degrees
for degrees in (1, 5, 10):
    cap = 0.98 * (NOMINAL["M"] + NOMINAL["m"]) * NOMINAL["g"] * np.tan(np.deg2rad(degrees))
    over = lambda t, x: np.deg2rad(30) - x[1]
    over.terminal = True
    sol = solve_ivp(lambda t, x: f(x, -cap), (0, 20), [0, np.deg2rad(degrees), 0, 0], rtol=1e-9, atol=1e-12, events=over, max_step=0.01)
    check(sol.status == 1 and np.all(np.diff(sol.y[1]) >= 0), f"{degrees} deg: the fall is not reversed with {cap:.1f} N")

# pole placement loses stability a little above the nominal pendulum mass
for factor, stable in ((1.07, True), (1.075, False)):
    _, Am, Bm = numeric({**NOMINAL, "m": NOMINAL["m"] * factor})
    check((max(np.linalg.eigvals(Am - np.outer(Bm, K["PP"])).real) < 0) == stable, f"pole placement, pendulum mass x {factor}: stable = {stable}")
raise SystemExit(f"{len(FAILURES)} failure(s)" if FAILURES else 0)
