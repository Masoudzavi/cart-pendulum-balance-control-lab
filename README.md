# Balance Control Lab

Cart–pendulum dynamics and balance control: an exact nonlinear model, the corrected linear model,
pole placement, LQR and input-output linearisation, with limits, disturbances, sampled control and
state estimation.

Independent engineering project by Masoud Esmaeili, 2026, extending an earlier university study.

![The home page: two controllers from the same 5° lean; pole placement has reached the end of the rail, LQR is still recovering](docs/hero.png)

A static website with 14 lessons, 7 laboratories that run the model in the browser and 16 figures, on
top of a Python reference engine. It is not published yet. To open it:

```
python -m http.server --directory site
```

- [Method](docs/METHOD.md)
- [Corrections to the original study](docs/ERRATA.md)
- [Development and checks](docs/DEVELOPMENT.md)
- [References](docs/REFERENCES.md)

## Known limitations

- Simulation only: nothing is verified on hardware or in MATLAB.
- Only the figures that show stored runs list run identifiers; the others are computed directly from the
  model, and no figure cites its source equation.
- The mechanics lab has no eigenmode overlay and no hold-to-push buttons (lesson 1 has them).
- Lesson 2 has no clickable diagram of the equilibrium positions.
- The 300-case limit sweep can be downloaded but is not shown on a page.
- Checked in Edge only; not in Firefox, Safari, on a phone or with a screen reader.

No licence has been chosen yet.
