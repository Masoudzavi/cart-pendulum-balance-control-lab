# Cart–Pendulum Dynamics & Balance Control Lab

Cart–pendulum dynamics and balance control: an exact nonlinear model, the corrected linear model,
pole placement, LQR and input-output linearisation, with limits, disturbances, sampled control and
state estimation.

**Independent Engineering Project, 2026** · Masoud Esmaeili

![The home page: two controllers from the same 5° lean; pole placement has reached the end of the rail, LQR is still recovering](docs/hero.png)

A static website with 14 lessons, 7 laboratories that run the model in the browser and 16 figures, on
top of a Python reference engine. It is not published yet. To open it:

```
python -m http.server --directory site
```

- [Method](docs/METHOD.md)
- [Repeatable scientific checks](validation/README.md), independent of the project code
- [Corrections to the original study](docs/ERRATA.md)
- [Development and checks](docs/DEVELOPMENT.md)
- [Roadmap proposal](docs/ROADMAP.md), not implemented
- [References](docs/REFERENCES.md)

## Method

The model is derived from the energies and checked by finite differences and an energy identity. Python
(adaptive eighth-order integration) is the reference; a fixed-step browser engine is tested against it.
Designs are compared on the same plant, scenario, limits and metrics, and every stored run carries its
configuration and an identifier.

## Selected findings (simulation)

Stability limits are numerical results for one set of gains on the linear model, varying one quantity at a time.

| Finding | Evidence |
|---|---|
| From 5° with 100 N, pole placement leaves a ±2.5 m rail without ever saturating (largest command 86 N) | `site/data/stress.json` |
| With unchanged gains, pole placement tolerates about 7 % extra pendulum mass, LQR R = 0.01 over twice the mass | `site/data/mismatch.json` |
| Sampled control becomes unstable above 0.188 s (pole placement) and 0.382 s (LQR R = 0.01) | `site/data/sampling.json` |
| Exact angle control from 0.2 rad leaves the cart 26 m away after 10 s | `site/data/angle_only.json` |

## Provenance

Extends an original study from 2025, carried out as university coursework, on a textbook-derived parameter
set. See [the corrections](docs/ERRATA.md) and [the development notes](docs/DEVELOPMENT.md).

## Known limitations

- Simulation only: nothing is verified on hardware or in MATLAB.
- Browser checks cover Edge and Firefox on Windows; not Safari, a real phone, touch input or a screen reader.

## Licence

Code: [MIT](LICENSE). Text, figures and data: [CC BY 4.0](LICENSE-content). Third-party material keeps its own
licences: see [THIRD_PARTY.md](THIRD_PARTY.md). Details are in [licensing](docs/licensing/LICENSING.md).
