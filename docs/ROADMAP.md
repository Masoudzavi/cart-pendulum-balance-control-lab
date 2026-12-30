# Roadmap proposal

Nothing here is implemented. Each item needs the author's approval, and neither belongs in a corrective release.

## v1.1: LQR redesign in the browser

**Goal.** A reader moves the weights Q and R and sees a new gain, its closed-loop poles and the response, computed
by a real solver rather than looked up.

**Solver.** Continuous algebraic Riccati equation for four states and one input. Proposed: ordered real Schur
decomposition of the Hamiltonian matrix, or Newton–Kleinman iteration started from the verified pole-placement
gain. The second is much less code in JavaScript and converges quadratically from any stabilising start.

**What must be shown, and tested.**

- Relative residual of the Riccati equation, symmetry and positive definiteness of P, stability of A − BK.
- A refusal, not a number, when the iteration does not converge or the residual is above its limit.
- Agreement with SciPy over a grid of weights, including the four stored presets.
- The weights in the project's own scaling. Stored presets use Q = diag(1/2², 1/(10°)², 1, 1), with angle in
  radians, and R from 0.01 to 0.2. A slider interface must show those units; raw values such as R = 25 describe a
  very different, far gentler design and need their own checks.

**Interface.** Sliders for position penalty, angle penalty and control effort, the resulting Q and R written out,
then gain, poles, response and limits, reusing the lesson 7 layout. Sign convention in every drawing: θ is
counter-clockwise from upright, so a pole leaning right has negative θ.

**Standardised benchmark.** The Control Tutorials for MATLAB and Simulink inverted pendulum
([model and requirements](https://ctms.engin.umich.edu/CTMS/index.php?example=InvertedPendulum&section=SystemModeling)):
M = 0.5 kg, m = 0.2 kg, b = 0.1 N·s/m, l = 0.3 m, I = 0.006 kg·m². Its state-space requirements, for a 0.2 m
position step, are: position and angle settle within 5 s, position rise time under 0.5 s, angle within 0.35 rad,
steady-state error under 2 %. Report each requirement as met or not for each design, with no tuning claims
beyond that. It would be a second plant, kept separate from this project's parameters.

**MATLAB cross-validation (optional).** A script using `lqr` and `lsim`, with the outputs stored beside the date and
MATLAB version. Until someone has run it, the project keeps saying that nothing is verified in MATLAB.

**Order.** Solver and tests, then benchmark table, then the interface.

## v2.0: swing-up, hybrid stabilisation and constrained MPC

```
hanging down  →  energy injection  →  capture test  →  LQR balance
                     ↑_______________________________________|  (leaves the capture set)
```

**Swing-up.** Energy shaping with a rail-keeping term, commanded as cart acceleration and converted to force through
the full nonlinear model, with the force limit applied to the result.

**Switching.** A capture test on the whole state, not the angle alone, with hysteresis so that the two laws cannot
chatter. The capture set has to be found numerically for each force limit and rail length. In this project's
stored runs, recovery under force limits is demonstrated only for leans of a few degrees, so capture far from
upright, such as with the rod nearer horizontal than vertical, must not be assumed.

**MPC.** Linearised or nonlinear MPC with force and rail constraints, compared with the clipped LQR on the same
disturbances. Needs a solver choice (a quadratic programme in the browser, or precomputed Python studies only),
a statement of horizon, period and terminal cost, and reporting of infeasibility and solve time.

**Acceptance.** Swing-up from rest without leaving the rail at a stated force limit; every switch logged; parity
between the engines including the switching instants; failures shown as failures.

**Risks.** Fixed-step and adaptive engines can switch at slightly different instants and then diverge; a real cart
adds friction and delay that none of this models.
