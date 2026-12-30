# Project 04: final handover

**RELEASED — v1.0.0 — MAINTENANCE MODE** (30 December 2026)

Feature development has stopped. Only defect fixes are expected.

## Release

| Item | Value |
|---|---|
| Release commit | `276db3dfab836ad06243ad28e47813d579fa33ff` |
| Tag and release | [`v1.0.0`](https://github.com/Masoudzavi/cart-pendulum-balance-control-lab/releases/tag/v1.0.0) |
| Repository | <https://github.com/Masoudzavi/cart-pendulum-balance-control-lab> |
| Website | <https://masoudzavi.github.io/cart-pendulum-balance-control-lab/> |
| Hosted CI on the release commit | [run 52785410453](https://github.com/Masoudzavi/cart-pendulum-balance-control-lab/actions/runs/52785410453), all six jobs passed |

This file was committed after the tag, so it is not part of the tagged release.

## Verification

- Python 3.11 and 3.12 on Windows and Ubuntu: 261 passed, 1 skipped (the identifier scan, run locally: passed).
- 66 JavaScript tests, including parity with the Python engine.
- Every stored study recomputed and every run identifier rebuilt; 69 study runs and 300 sweep cases agree in
  the standalone checks; claim and model checks passed.
- Edge and Firefox: 28 pages, 168 visits, 88 downloads, no problems. 200 % zoom in Edge.
- Live site: 170 of 170 files identical to the repository; 31 experiments on 28 pages loaded without error.
- No identifier, personal address or machine path found in history or CI logs.

**Not tested:** Safari, a real phone or touch input, a screen reader, macOS, MATLAB, hardware.

One local Firefox run before release reported 17 experiment-load and equation-markup errors. An immediate
rerun on the same files and every hosted run were clean. The cause is not known.

## What the project contributes

A reproducible simulation study of one cart–pendulum: the exact model and a corrected linearisation; pole
placement, LQR and angle-only linearisation compared under stated limits; sweep, disturbance, sampling,
mismatch and observer studies with stored configurations; and lessons and browser laboratories built on them.
No new control theory and no experimental result is claimed.

## Limitations

Linear viscous damping, no actuator dynamics, dry friction or quantisation. Recovery is a finite-time test and
sampled cases are not a region of attraction. LQR weights and the plant are fixed in the browser. The checks
were written with the same assistance as the code; no independent person has reviewed the science. The lessons
have not been tried on a learner.

## Documentation, licence and rights

README, method, errata, references, changelog, citation file and review records are in the repository. Code is
MIT; text, figures and data are CC BY 4.0; KaTeX keeps its own licences. The author confirmed the right to
publish a rebuild of the 2025 coursework study; that was not checked from documents.

## Possible future work, not scheduled

- Proposals in [ROADMAP.md](ROADMAP.md).
- A real-phone, Safari and screen-reader check; a reader new to the subject; an independent scientific review.
- Find the cause of the single Firefox failure if it recurs.

## Description for a portfolio or application

> Built and published a simulation laboratory for cart–pendulum balance control: nonlinear modelling, pole
> placement, LQR and input-output linearisation under actuator and track limits, with sampled control and
> state estimation, a Python reference engine tested against a browser engine, and reproducible stored
> experiments. Simulation only.
