# Cart–Pendulum Dynamics & Balance Control Lab

**Independent Engineering Project, 2026** · Masoud Esmaeili

A cart on a finite rail carries an inverted pendulum, and one horizontal force has to hold four states:
cart position, pole angle and their rates. The question is what a controller can do with that single input
once the force is limited, the track ends, the plant is not quite the model and not every state is measured.

![The home page: two controllers from the same 5° lean; pole placement has reached the end of the rail, LQR is still recovering](docs/hero.png)

A static website with 14 lessons, 7 laboratories that run the model in the browser and 16 figures, on top of
a Python reference engine. Everything is numerical simulation; nothing has been run on hardware.

**[Open the interactive laboratory](https://masoudzavi.github.io/cart-pendulum-balance-control-lab/)** · [Release v1.0.0](https://github.com/Masoudzavi/cart-pendulum-balance-control-lab/releases/tag/v1.0.0)

## Model

With M<sub>t</sub> = M + m, J<sub>t</sub> = J + ml² and h = ml, angle θ measured from upright:

$$M_t\ddot p - h\cos\theta\,\ddot\theta + h\sin\theta\,\dot\theta^2 = F - c\dot p$$

$$-h\cos\theta\,\ddot p + J_t\ddot\theta - hg\sin\theta = -\gamma\dot\theta$$

Cart 10 kg, pendulum 80 kg with 100 kg·m² about its centre of mass, 1 m from the pivot. Feedback design uses
the linearisation about upright; the constraint studies use the nonlinear equations. See [the method](docs/METHOD.md).

## Controllers and estimation

- Pole placement with a reference gain.
- LQR with four input weights.
- Angle-only input-output linearisation, which shows what controlling one coordinate leaves free.
- Zero-order-hold sampling, actuator saturation, force pulses and parameter mismatch.
- A sampled predictor observer with position or position-and-angle sensors (not a Kalman filter).

## Selected results (simulation)

1 m step on the nonlinear plant with no force or rail limit:

| Design | 2 % settling (s) | Peak force (N) | Overshoot (%) |
|---|---|---|---|
| Pole placement | 24.56 | 3.573 | 4.91 |
| LQR R = 0.01 | 25.26 | 5.000 | 2.95 |
| LQR R = 0.2 | 54.00 | 1.118 | 3.98 |

| Finding | Evidence |
|---|---|
| From 5° with 100 N, pole placement leaves a ±2.5 m rail without ever saturating (largest command 86 N) | `site/data/stress.json` |
| With unchanged gains, pole placement tolerates about 7 % extra pendulum mass, LQR R = 0.01 over twice the mass | `site/data/mismatch.json` |
| Sampled control becomes unstable above 0.188 s (pole placement) and 0.382 s (LQR R = 0.01) | `site/data/sampling.json` |
| Exact angle control from 0.2 rad leaves the cart 26 m away after 10 s | `site/data/angle_only.json` |

Stability limits are for one set of gains on the linear model, varying one quantity at a time.

## Demonstration

The site is at <https://masoudzavi.github.io/cart-pendulum-balance-control-lab/>. To run it locally, from a clone:

```
python -m http.server --directory site
```

Then open <http://localhost:8000>.

## Reproduce

Python 3.11 or 3.12 and the Node version in `.nvmrc`:

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock     # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m pytest -q
node --test tests/js/*.test.mjs
.venv/Scripts/python scripts/verify_data.py
```

`verify_data.py` recomputes every stored study and its run identifier. Committed data was generated with
Python 3.12; 3.11 agrees within the documented tolerances but not byte for byte.

## Limitations

- No hardware, measured data or MATLAB comparison; linear damping only; no actuator dynamics, dry friction or quantisation.
- Recovery is a finite-time test; a grid of simulated cases is not a region of attraction.
- LQR weights and the plant are fixed in the browser; only the closed-loop poles can be chosen.
- Checks were written with the same assistance as the code; no independent person has reviewed the science.
- Browser checks cover Edge and Firefox; not Safari, a real phone, touch input or a screen reader.

## Documents

- [Method](docs/METHOD.md) and [repeatable scientific checks](validation/README.md)
- [Corrections to the original study](docs/ERRATA.md)
- [Development and checks](docs/DEVELOPMENT.md), [changelog](CHANGELOG.md), [review records](docs/review/README.md)
- [Roadmap proposal](docs/ROADMAP.md), not implemented
- [References](docs/REFERENCES.md)

## Provenance

Extends an original study from 2025, carried out as university coursework, on a textbook-derived parameter
set. The corrected model, both simulation engines, the added studies and the site are new work from 2026.

## Licence

Code: [MIT](LICENSE). Text, figures and data: [CC BY 4.0](LICENSE-content). Third-party material keeps its own
licences: see [THIRD_PARTY.md](THIRD_PARTY.md). Details are in [licensing](docs/licensing/LICENSING.md).
