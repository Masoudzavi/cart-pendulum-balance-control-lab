# Scientific validation report

28 December 2026. Simulation only: nothing here is validated against hardware, measured data or MATLAB.

## Method

Checks were made with code that does not import the project wherever that was possible: a symbolic
derivation in SymPy, a separate integrator written on NumPy and SciPy, and separate linear-algebra
calculations. Sanitised versions are now in [`validation/`](../../validation/README.md): they import nothing
from the project, state their tolerances and can be run by a third party. They were written by the same
development assistant that helped build the project, so this is **not an independent peer review**. The sweeps
over tolerance, step size, seeds and recovery margin below were run once with scripts that are not kept.

## Results

| Topic | Check | Result |
|---|---|---|
| Equations of motion | Euler–Lagrange derivation from the centre-of-mass coordinates | same accelerations |
| Linearisation and signs | symbolic Jacobian | A(3,4) = −8.16e-5, A(4,3) = −8.163e-4, both negative |
| Units | 200 random states with mass, length and time units rescaled | relative residual 7e-17 |
| Open-loop poles | independent A | +2.682873, −2.683690, −0.001111, 0 |
| Equilibria | finite differences at θ = 0 and π | upright has a positive real pole; hanging is a damped oscillation at √(Mt·m·g·l/μ) |
| Energy | work-minus-losses identity | holds in Python and browser |
| Controllability | determinant without friction | −4.2649e-7, equal to −g²h⁴/μ⁴ |
| Observability, angle only | rank | 3 (cart position lost); 2 without cart damping |
| Pole placement and LQR | independent placement and Riccati; stable subspace of the Hamiltonian | gains agree; relative difference ≤ 1.3e-12 |
| Transfer functions | polynomial against (sI − A)⁻¹B at complex points | agree; zeros ±2.087 |
| Studies | 36 limit, 12 disturbance and 18 sampling runs re-integrated separately | 66 of 66 same outcome and stop time |
| Noise study | five other random seeds | 6.1–6.4 N with two sensors, 35.9–36.5 N with position only; stored 6.3 and 36.8 |
| Solver tolerance | all 300 sweep cases at rtol 1e-12 | no outcome changes; stop times move < 1e-6 s |
| Time step | 23 of the 92 sweep cases that border another outcome, max step 0.01 s | no outcome changes; < 1e-6 s |
| Monotonicity | sweep outcomes against force and lean | no case where more force or a smaller lean turns recovery into failure |
| Recovery margin | every recovered sweep case | uses at most 6.5 % of any recovery band |
| Settling | 1 ms output grid and tighter tolerance | changes by at most 6 ms; peak and overshoot unchanged |
| Observer | augmented linear recursion; final sample | agrees; last estimate errors < 1e-18 without noise |
| Mass mismatch, pole placement | Jacobian of the nonlinear plant | stable at 1.07, unstable at 1.075 (linear boundary 1.0725) |
| Browser parity | 12 reference cases and all 300 sweep cases | same outcomes; sweep stop times within 2 ms |
| Pole placement in the browser | five pole sets against SciPy | gains within 1e-5, mass and period limits within 1e-4 |
| Stored traces | every stored sample against a full-rate recomputation | within the per-signal tolerances in `docs/METHOD.md` |

## Surprising results, examined

**A noise-free observer moved the cart five times less than measuring the state.** The stored observer runs
start with a zero estimate while the pole leans 2°. Starting at the true angle matches measured-state
feedback to within 0.6 mm (0.94 m, 66 N); the zero start gives 0.19 m and a 104 N peak. The initial error gives a
different early force, which leaves much less of the slow cart mode excited (−0.06 m against −0.81 m at
5 s). It is a property of this one initial error, not of observers. The starting estimate was not recorded
or explained before this review.

**Pole placement tolerates only 7 % extra pendulum mass.** Confirmed from the nonlinear Jacobian. It follows
from this design's slow poles and this plant's proportions; it is not a statement about pole placement.

**LQR at a 0.4 s update is "not recovered", not stopped.** 0.4 s is just above the critical periods (0.382 s
and 0.394 s). The loop is unstable and growing but has reached no limit by 70 s, with a 2 kN peak force and
no force limit in that study. The label is correct by its definition and must not be read as "nearly works".

**The bounded angle-only run commands about 2 MN.** As cos θ → 0 the law divides by it. The actuator is
clipped at 150 N and the run stops at the declared decoupling margin.

**Below the threshold force no run recovers.** The threshold is a necessary condition within ±30°, from
θ̈ at rest; centripetal terms cannot close the gap inside that boundary (bounded numerically for 1°–10°).

**A browser run passed through the singularity.** See D19 in the engineering review. It shows that agreement
on tested cases does not cover untested ones: the clipped angle-only case was not among the parity cases.

## Numerical reproducibility

Python 3.12 is the environment that generates the committed data, and it reproduces all of it byte for byte.
Python 3.11, with NumPy 2.4.6 and SciPy 1.17.1, passes verification but writes a few files with differences in
the last stored digit (values are in the release report).

## Limitations

- Linear viscous damping only; rigid bodies; no actuator, sensor or computation delay beyond sampling.
- Recovery is a finite-horizon test, not a stability proof; the sweep is not a region of attraction.
- Mismatch boundaries are linear and one parameter at a time.
- The observer is not optimised for the noise; results depend on its chosen poles and start.
- Time-step convergence was checked on a sample of boundary cases, not on every stored run.
- Agreement between two implementations by the same author does not rule out a shared wrong assumption;
  the symbolic derivation reduces but does not remove that risk.
