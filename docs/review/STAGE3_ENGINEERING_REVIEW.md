# Stage 3 engineering review

28 December 2026. Reviewed from commit `d640f7d` (end of Stage 2); corrective round from `910fec1`
(release candidate 1). The review was carried out by the same
assistant that helped build the project, with the author's direction; it is not an external review.

## Verdict

The stored results held up: no stored outcome, gain or metric was found to be wrong. One **browser
experiment did show a wrong outcome** (D19), found in the corrective round; release candidate 1 had it.
Everything else was in statements, records, checks and portability. All defects below are corrected. The project is ready for the
author's review as a private release candidate; publication still has open decisions (see
`../PUBLICATION_CHECKLIST.md`).

## Defects

Test names are in `tests/python`, `tests/js` or `tests/browser`. Results of the final run are in
`FINAL_RELEASE_CANDIDATE_REPORT.md`; every test listed here passed.

### Reproducibility and records

| ID | Original behaviour | Root cause | Correction | Independent evidence | Regression test |
|---|---|---|---|---|---|
| D1 | The page generator would not start on Python 3.11, half of the CI matrix | backslash inside an f-string expression, allowed only from 3.12 | value moved out of the expression | Python 3.10 refused to compile it; 3.11 now runs the suite | fresh-clone run on 3.11 |
| D2 | Run identifiers would differ between platforms | hash of gains at full precision | hash of the configuration at 8 significant digits | a relative change of 1e-13 gave a new hash before | `test_run_id_ignores_the_last_bits_of_a_number` |
| D3 | `verify_data.py` could fail on another platform with identical results (found by reading; not observed) | it compared thinned traces sample by sample, and which samples survive depends on last bits | compares first, last, lowest and highest of each column | those four are what thinning guarantees | `test_data_comparison_ignores_which_samples_thinning_kept` |
| D4 | Browser downloads omitted the plant, solver settings, matrices and observer design; corrected and historical linear runs had the same identifier | configuration held only the call options | all are recorded | downloads inspected | `gaps/experiments` “a downloaded run names its plant…”; download checks in `smoke.py` |
| D5 | Open-loop downloads reported settling and overshoot against the applied force | the force was passed as the position reference | scored without a reference | metric definitions | same JavaScript test |
| D15 | Stored observer runs started from a zero estimate, unrecorded and unexplained; one looked like an observer benefit | starting estimate not part of the run record or any page | recorded in every run, explained in Lesson 11 and the method note, matched-start case added | started at the true angle: matches measured-state feedback within 0.6 mm | `test_a_correctly_started_noise_free_observer_is_plain_state_feedback` |

### Scientific statements

| ID | Original statement | Root cause | Corrected | Independent evidence | Regression test |
|---|---|---|---|---|---|
| D7 | “A small lean doubles about every 0.258 s” | the growing-mode rate quoted as the whole response | the first doubling from rest takes about 0.49 s; later ones 0.258 s | θ = θ₀ cosh λt; separate integrator: 0.491, 0.278, 0.263, 0.260 s | `test_the_first_doubling_from_rest_is_slower_than_the_later_ones` |
| D8 | Lesson 5 implied a force step first moves the cart the wrong way | open-loop and closed-loop behaviour mixed | with no controller the cart never goes left; the wrong-way start appears once a loop holds the pole | 20 s linear and 1.5 s nonlinear open-loop runs never negative | `test_the_claims_about_first_motion` |
| D9 | “A lighter penalty also places a fast pole near the mirror image” | muddled sentence | all four LQR designs keep a fast pair near −2.68 | closed-loop eigenvalues | `test_every_design_keeps_a_fast_pair_at_the_mirrored_pole` |
| D10 | The force threshold was stated without its range of validity | centripetal term ignored | holds for the fall from rest within the 30° boundary | numerical bound over 1°–10° | `test_below_the_threshold_force_even_the_largest_push_does_not_reverse_the_fall` |
| D11 | Lesson 12 asked when the wrong-way motion disappears and did not answer | omission | gone from r = 2.25 m in these steps, although zeros stay in the right half-plane | closed-loop runs for seven heights | `test_the_claims_about_first_motion` |

### Interface and teaching

| ID | Original behaviour | Root cause | Correction | Evidence | Regression test |
|---|---|---|---|---|---|
| D12 | Heading level skipped on the laboratory index | missing level | added | page review | `test_heading_levels_are_not_skipped` |
| D13 | Rail stops drawn where the cart's centre stops, so the cart body passed through them | limit applies to the centre, drawing showed solid stops | a labelled dashed line marks the limit for the pivot | screenshots | limit-line check in `smoke.py` |
| D14 | Energy chart showed the same tick label repeatedly | three significant figures for closely spaced ticks | decimals follow the tick spacing | screenshot | “neighbouring axis ticks never share a label” |
| D16 | A cart beyond the drawing was clamped without saying so | no message | the drawing states that the cart is off view | code review | none: not covered by a test |
| D17 | Several lessons stated results without deriving them; no visible progression | writing | derivations added to nine lessons, links between lessons, five parts | page review | structure test only |
| D18 | Lesson 1 exercise did not say which side the target was | wording | stated | — | none |

Also corrected during the review: the new privacy rule matched its own source, and GitHub's web-merge
committer address would have failed the author check.

## Corrective round (release candidate 2)

| ID | Original behaviour | Root cause | Correction | Independent evidence | Regression test |
|---|---|---|---|---|---|
| D19 | Lesson 13 in the browser, ±2.5 m rail and 150 N: the run passed through 90°, went on to about 116° and reported “rail limit” at 1.95 s. The Python reference stopped at 1.80 s at the decoupling singularity | the event watched \|cos θ\| − 0.001, which is positive again after a step jumps across 90°, so no sign change was seen | the signed cosine is watched, in both engines | stored Python result (1.801831 s); separate integrator in `validation/check_studies.py` | `test_a_coarse_step_cannot_jump_over_the_decoupling_singularity`; JavaScript equivalent; parity case `angle-only-capped` |
| D20 | Equal-scale pole plots could put poles outside the drawing | the vertical range came from the horizontal spread only | both ranges contain every point at one scale | screenshot: two of four poles were missing | “an equal-scale pole plot contains every pole” |
| D21 (was D3, completed) | `verify_data.py` compared only the first, last, lowest and highest value of each thinned signal | too weak a summary | every stored sample is compared with the fresh full-rate sample at the same instant; order, coverage, end, terminal event and metrics are checked | a trace with two samples swapped, same ends and extremes, now fails | `test_reordered_values_with_the_same_ends_and_extremes_are_rejected` and six altered-trajectory cases |
| D22 (was D2, completed) | run identifiers rounded the whole configuration to 8 digits, so experiments differing below that shared an identifier | rounding applied to chosen values as well as computed gains | only computed gains are rounded; policy in `docs/METHOD.md` | — | `test_run_id_rounds_computed_gains_and_nothing_else`, `test_every_stored_identifier_stands_for_one_configuration` |

Why the browser and stored results disagreed without any test noticing: parity cases did not include the
clipped angle-only run. It is now one of 12.

### The three lesson contracts

| Lesson | Added | Check |
|---|---|---|
| 7 | move two pole pairs; Ackermann gain computed in the browser; requested and achieved poles, gain, tracking, settling, overshoot, peak force, mass and update-period limits, original poles alongside | gains and both limits match SciPy (`design.test.mjs`) |
| 12 | labelled poles and zeros; frequency marks on magnitude and phase; table of marks; physical reading and limits of the open-loop curves | mark positions and half-plane flags tested; labels checked inside the drawing at phone width |
| 13 | applied and commanded force on separate plots (commanded on a logarithmic scale), authority cos θ, cart velocity, reason and time of termination, deviation while clipped and not | `gaps.test.mjs` |

Lessons 6, 8 and 12 now open with a plain-language account; the derivations of the Riccati equation and of the
sensitivity bound, and the PBH test, are behind a “Going further” disclosure.

## The four specification gaps

All closed: see rows G1–G4 of `REQUIREMENTS_TRACEABILITY_MATRIX.md`.

## Teaching review

Read once as a newcomer and once as a control engineer, by the reviewer named above.

- **Works:** each lesson asks for a prediction, gives a picture, derives, lets the reader test and ends with an
  answered exercise; the order now follows one argument from falling to judging a design.
- **Weak:** lessons 6, 8 and 12 are dense for a first course; lesson 7 cannot move poles; no lesson has been
  tried on a real learner.

## Visual review

Before and after, same view and width:

![Mechanics laboratory](screenshots/lab-mechanics.png)
![Lesson 2](screenshots/lesson-02.png)
![Bottom of the limits laboratory](screenshots/lab-limits-sweep.png)
![Animation limits](screenshots/lab-limits-rig.png)
![Gallery](screenshots/gallery.png)
![Home at 390 px](screenshots/home-mobile.png)

Open observations: the navigation takes two rows on a phone; the 300-case grid scrolls sideways there;
gallery figures are small on a phone and open at full size on tap.
