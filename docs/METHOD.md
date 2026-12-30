# Method

## Model

State `x = [p, θ, v, ω]`: cart position and force are positive to the right, the angle is
counter-clockwise from upright. Nominal values are in `configs/plant.json`
(M = 10 kg, m = 80 kg, J = 100 kg·m², l = 1 m, c = 0.1, γ = 0.01, g = 9.8 m/s²).

With Mt = M + m, Jt = J + m l² and h = m l:

```
[ Mt          -h cos θ ] [p̈]   [ F - c v - h sin θ ω²  ]
[ -h cos θ    Jt       ] [θ̈] = [ h g sin θ - γ ω       ]
```

The linear model about upright has negative cross-damping terms (see `ERRATA.md`).

## Evidence labels

Every run carries one of these.

| Label | Meaning |
|---|---|
| H | historical: the original study's linear matrix and gains |
| C | corrected linear model |
| N | nonlinear plant |
| X | extension added here (limits, disturbances, sampling, mismatch, estimation) |

## Controllers

- **Pole placement** at the four poles listed in `configs/controllers.json`.
- **LQR** with state scales 2 m, 10°, 1 m/s, 1 rad/s and four input weights.
- **Angle-only input-output linearisation**, which sets θ̈ exactly and leaves the cart free.
- State feedback is `F = kr·r − K x`. The prefilter `kr` gives unit DC gain to position; it is not
  integral action.

The stored and preset gains are computed in Python, and the browser engine receives them. One experiment, lesson 7’s pole placement, computes its own gain in the browser (`design.js`, Ackermann’s formula), reports the polynomial residual and warns about repeated poles. LQR gains are never computed in the browser.

Stability limits quoted for pendulum mass, other parameters and update period are numerical results for one gain, one linear model and one parameter varied at a time. They are not margins of the nonlinear system or of another configuration.

## Simulation

- Reference: SciPy DOP853 with `rtol 1e-9`, `atol 1e-11`.
- Browser: fixed-step RK4, tested against the Python results in `tests/js/parity.test.mjs`.
  The force clip makes the right-hand side non-smooth, so limit times in saturated cases converge
  to about 10 µs rather than at the fourth-order rate.
- A run ends at the horizon, the rail limit, the angle limit, the decoupling singularity or a
  numerical limit. The terminal sample is kept.
- A disturbance pulse is an external force. It is added after the actuator force is clipped.

## Metrics

Definitions are in `src/cartpendulum/metrics.py`. Recovery means that the horizon completed and
that, over the last 2 s, the state stayed within 0.02 m, 0.5°, 0.02 m/s and 0.5°/s of the target.
"Not recovered by horizon" is not the same as unstable, and a finite set of simulated cases is not
a region of attraction.

## Force needed to reverse a fall

From rest at angle θ₀, starting to reverse the fall needs `|F| > (M + m) g tan θ₀`: 30.8 N at 2°,
77.2 N at 5° and 155.5 N at 10°. This is necessary, not sufficient.

## Studies

- **Disturbance**: a 0.5 s push of 20 to 150 N, with a 200 N actuator and a ±2.5 m track.
- **Sampling**: zero-order hold. The linear loop loses stability at a period of 0.188 s for pole
  placement, 0.382 s for LQR R = 0.01 and 0.394 s for LQR R = 0.1.
- **Mismatch**: one plant parameter scaled at a time with the gains unchanged. The reported factors
  are linear stability boundaries. "None" means none was found between 0.2 and 5.
- **Estimation**: sampled predictor observer at 0.01 s on the nominal model (the estimate starts at zero in the
  stored runs unless the run says otherwise, and every run records it), with position and angle
  sensors or position alone, seeded Gaussian noise, and ten seeds for the spread. With the angle
  sensor alone the state is not observable. With sensor noise the runs do not stay inside the
  recovery bands, so they are reported as "not recovered by horizon". A Kalman filter is not
  included.

## Run identifiers

An identifier is the first 12 hex digits of the SHA-256 of a run's configuration: model and metrics version,
plant, controller, options (initial state, reference, limits, pulse, sampling, noise seed and starting estimate)
and solver. All chosen values count at full precision. Only the computed gains are rounded, to 8 significant
digits, so that another platform's linear algebra gives the same identifier. Consequences: two hand-made
designs whose gains differ by less than about 1 part in 10⁸ share an identifier; a default and the same value
written explicitly give different identifiers.

Exported configurations are not rounded like results: they are written at full precision (gains at the 8 digits
that are hashed), so every identifier can be recomputed from the JSON alone. A study run holds its own
configuration. A row of the 300-case sweep is its controller's entry in `configurations` with the row's initial
angle and force limit; a row of the seed spread is `seed_spread_configuration` with the row's seed.
`experiments.sweep_row_configuration` and `seed_configuration` state the two rules.

## Recovery and disturbances

A run has recovered when it reached its horizon, lasted at least 2 s, and every sample of the last 2 s of
simulated time is inside all four bands. The window is time, not a number of samples.

A run with a force pulse also reports `disturbance_outcome`: `not applied` (zero force, or the pulse starts at or
after the end of the run), `run ended early` (the run stopped at a limit after the pulse began), `recovered`, or
`not recovered` (including a pulse still acting at the horizon). `recovery_after_s` exists only for `recovered`.

## Controllers at 90 degrees

The angle-only law divides by cos θ. A run that reaches |cos θ| = 0.001 stops with `decoupling singularity`.
Where |cos θ| < 10⁻⁶ the law has no value: the command and applied force are `null` in JSON and empty in CSV. Browser runs carry a shorter 32-bit label (`web-…`), which names a
download and is not proof of identity.

## Checking the data

`scripts/verify_data.py` checks the hashes, the consistency of every stored run, that the CSV files follow from
the JSON files, and then recomputes every study at full rate. Each stored sample is compared with the fresh
sample at the same instant; nothing is interpolated, so nothing past the end of a run can match.

| Signal | Absolute | Relative |
|---|---|---|
| time | 2e-5 s | 0 |
| position, velocity, angular rate | 2e-5 | 1e-5 |
| angle | 2e-6 rad | 1e-5 |
| commanded and applied force | 2e-3 N | 1e-4 |
| disturbance | 1e-9 N | 0 |

The committed data is generated with Python 3.12. Python 3.11 with its older NumPy and SciPy reproduces it
within these tolerances but not byte for byte; the differences seen are in the last stored digit.

## Stored data

`site/data` holds JSON with the configuration of every run, CSV summaries and a SHA-256 manifest.
Metrics are computed from the full 0.01 s trace. The stored trace is thinned, keeping the first and
last samples and the minimum and maximum of every column in each of 80 time intervals.
