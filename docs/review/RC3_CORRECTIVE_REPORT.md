# Corrective release report: 1.0.0rc3

30 December 2026. Branch `corrective/1.0.0rc3`, from `main` at `f58971b` plus the licence commit `93c2403`.
Nothing is merged, published or tagged. This report supersedes `FINAL_RELEASE_CANDIDATE_REPORT.md`, which
describes 1.0.0rc2.

## Findings

All six were reproduced on the unchanged code before anything was edited.

| | Finding | Before | After |
|---|---|---|---|
| A | Lesson 12 kept the nominal denominator, poles and plant when rotational damping changed | at 1000 × damping the page showed poles ±2.68; the selected plant has −2.7300 and 2.6374 | zeros, poles, both curves and the step come from the selected plant |
| B | Exported JSON rounded configurations to 7 digits | 88 of 91 study runs did not give back their identifier (the 3 angle-only runs did) | every study run, 300 sweep rows and 10 seed rows give it back |
| C | A pulse edge between samples advanced the observer early | zero-force pulse changed the estimate by up to 0.181 (Python) and 0.011 (browser); motion unaffected | difference below 1e-9 in both engines |
| D | The standalone check judged recovery on the last 100 samples, not the last 2 s | the window depended on how densely a run was sampled | time window, `validation/recovery.py` |
| E | A start at 90° with the angle-only law | uncaught `DomainError` (Python) and `RangeError` (browser) | stops at t = 0 with `decoupling singularity`; undefined force is `null` / empty |
| F | A push scheduled after the horizon counted as recovered from | push at 30 s in a 20 s run: `recovered`, after 0.0 s | `push not applied`, no recovery time |

**A.** The LQR gain is not redesigned: it is the one found at nominal damping, and the page says so and shows the
closed-loop poles it gives with the selected damping. Tested at 0, 1 and 1000 × damping.

**D.** The finding applies to the validation script only. Both engines already used time. No stored outcome
changes under the corrected rule: all 300 sweep cases and 69 study runs still agree.

**F.** Four outcomes are now distinguished: `not applied`, `run ended early`, `recovered`, `not recovered`. A
push still acting at the horizon is `not recovered`.

## Pole placement

The gains were not at fault: the relative error of the characteristic polynomial stayed near 1e-15 for nominal,
repeated and extreme pole sets. With repeated poles the *computed roots* were only good to about 3e-4, which the
page did not say, and requested and achieved poles were matched to nearest neighbours, not one to one. Now the
pairing is one to one, the polynomial residual is shown, and repeated poles, a large residual or an unsettled
root iteration raise a warning.

## Found while checking the screens

Two faults in Lesson 12 at 1000 × damping, seen in phone-width screenshots and not caught by the automated
checks: the pole at the origin was printed as `3.7e-30`, and three frequency labels were drawn on top of each
other. Both are fixed and have a regression test.

## Numerical effect on stored results

Compared with `f58971b`, over 91 study runs and 300 sweep rows:

| Quantity | Change |
|---|---|
| Previously reported metrics | none |
| Stored traces | none |
| Sweep status and stop time | none |
| New field `disturbance_outcome` | 12 disturbance runs: `recovered` or `run ended early` |
| Run identifiers | **all changed**, because the metrics version is now 2 |

The stored studies never exercised A, C, E or F, which is why no test had failed.

## Local verification

Windows 11, Python 3.12.10, working copy.

| Check | Result |
|---|---|
| Python tests | 259 passed, 1 skipped (identifier scan, run separately) |
| JavaScript tests | 66 passed |
| `verify_data.py`, full recomputation, identifiers from stored JSON | data verified |
| `check_model.py` | 25 of 25 |
| `check_studies.py --sweep` | 69 study runs and 300 sweep cases agree |
| `check_claims.py` | 9 of 9 |
| Browser, Edge | 28 pages, 168 visits, 88 downloads, 200 % zoom, 0 problems |

No tolerance or existing assertion was loosened.

## Hosted CI

Commit `b324420`, run 52726260779: all six jobs passed.

| Job | Result |
|---|---|
| Ubuntu and Windows, Python 3.11 and 3.12 | 259 passed, 1 skipped; 66 JavaScript tests; data verified; three validation scripts, sweep 300 of 300 |
| Windows, Edge (Chromium 159) | 28 pages, 168 visits, 88 downloads, 200 % zoom, 0 problems |
| Windows, Firefox 162 | 28 pages, 168 visits, 88 downloads, 0 problems |

Python 3.11, Ubuntu and Firefox were run in CI only in this round. The identifier scan is skipped there, since no
secret is stored on GitHub; it was run locally, and the CI log was searched for the identifier, personal
addresses and private paths with no hit.

## Other changes

- Outdated statements that the browser never designs a controller are corrected (method, research and lab pages).
- Stability boundaries are described as numerical results for one gain set and one linear model.
- CI now also runs Firefox and the 300-case sweep.
- `docs/ROADMAP.md` proposes v1.1 and v2.0. Neither is implemented.
- The README hero was recaptured.

## Scientific limitations

- Simulation only: no hardware, measured data, MATLAB, actuator dynamics, dry friction or quantisation.
- LQR weights and gains are fixed presets; only poles can be chosen. Lesson 12 keeps the nominal gain.
- Recovery is a finite-time test; 300 sampled cases are not a region of attraction.
- Parity and verification cover the tested cases. Three of this round's six findings lay outside them.
- Near 90° the angle-only law commands very large forces; a stop there says the law fails, not what a machine
  would do.
- The validation scripts were written by the same development assistant and are not an independent peer review.
- Accessibility: no screen reader or touch test. 200 % zoom in Edge only.
- Not tested: macOS, Safari, a real phone. The lessons have not been tried on a learner.

## Remaining publication conditions

1. The author's right to publish a rebuild of the 2025 coursework study.
2. The author's review of this branch, then approval to merge.
3. Separate approval for making the repository public, enabling Pages or any release or tag.
