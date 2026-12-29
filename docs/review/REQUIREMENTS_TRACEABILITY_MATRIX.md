# Requirements traceability matrix

Status: **Met**, **Partly** (with what is missing), **Not done**, **Not verifiable here**. Paths are relative
to the repository root.

## 1. The four specification gaps

| # | Requirement | Status | Implementation | Test or evidence |
|---|---|---|---|---|
| G1 | Every gallery figure has equation reference, generation method, parameters and a dataset identifier | Met | `scripts/render_figures.py` (`PROVENANCE`), `site/assets/figures/*.provenance.json`, numbered equations E1–E10 on the reference page | `tests/python/test_site.py::test_every_figure_has_verifiable_provenance` |
| G2a | Eigenmode overlay in the mechanics laboratory | Met | modal charts and "start on a mode" in `experiments.js`; vectors in `lab.json` | `tests/js/gaps.test.mjs`: A v = λv, modes sum to the linear response, single-mode start |
| G2b | Accessible hold-to-push controls | Met (keyboard and pointer; not tried on a touch screen or screen reader) | `site/assets/js/manual.js`, with 0.1 s step buttons as the non-timed alternative | `tests/browser/smoke.py::new_features` |
| G3 | Interactive equilibrium diagram in Lesson 2 | Met | `site/assets/js/equilibrium.js` | `gaps.test.mjs` (torque signs, eigenvalues), browser test |
| G4 | 300-case sweep visualisation with clickable cells, classes, times, data | Met | `site/assets/js/sweep.js` on the limits laboratory | all 300 outcomes and stop times reproduced in the browser engine (`gaps.test.mjs`); keyboard and click in the browser test |

## 2. Scientific audit

| Topic | Status | Evidence (details in `SCIENTIFIC_VALIDATION_REPORT.md`) |
|---|---|---|
| Nonlinear equations, linearisation, signs | Met | independent symbolic derivation; finite differences in tests |
| Units and dimensions | Met | unit-change invariance, residual below 1e-12 |
| Equilibria, energy | Met | tests and equilibrium eigenvalues |
| Controllability, observability | Met | independent ranks; frictionless determinant |
| Pole placement, LQR | Met | independent gains; Hamiltonian cross-check |
| Transfer functions, poles, zeros | Met | compared with the state-space response |
| Observer timing, initialisation, final sample | Met | augmented recursion; last-sample check |
| Disturbance, saturation, rail termination | Met | 66 runs re-integrated separately |
| Recovery and settling definitions | Met | margins and finer-grid recomputation |
| Feedback linearisation, singularity, internal dynamics | Met | tests; analysis in the report |
| Python and JavaScript parity | Met | 12 reference cases and 300 sweep cases; D19 found and fixed |
| Convergence and solver sensitivity | Met | tolerance and step studies |
| Every quantitative claim supported | Partly | numbers on pages come from the data at build time; quoted numbers in `docs/` and README are tested; qualitative sentences were reviewed by hand |

## 3. Teaching

| Requirement | Status | Note |
|---|---|---|
| 14 lessons, each: intuition, derivation, experiment, interpretation, limitation, exercise with answer | Met | structure tested; content reviewed by the author of this report only |
| Coherent progression | Met | five parts on the learning page; each lesson links back |
| Reviewed by a real beginner and a real expert | Not done | the review is one assistant taking both viewpoints |

Lesson and laboratory contracts from the design specification that are only partly met:

| Contract | Missing |
|---|---|
| Optional Kalman, swing-up, MPC, integral control | excluded by the author’s decision |

The three contracts that were partly met in release candidate 1 are now met:

| Contract | Implementation | Test |
|---|---|---|
| Lesson 7: shift poles and predict effort | `design.js`, “placement” experiment | `design.test.mjs`, browser check |
| Lesson 12: labelled poles and zeros on the frequency experiment | `charts.js` marks and labels | `gaps.test.mjs`, browser check |
| Lesson 13: command and applied force, separately | “paradox” experiment | `gaps.test.mjs`, browser check |

## Corrective requirements

| Requirement | Status | Evidence |
|---|---|---|
| Trajectory verification on reference instants, no extrapolation | Met | `src/cartpendulum/verify.py`, `tests/python/test_review.py` |
| Reordered trajectory with equal ends and extremes rejected | Met | same |
| Run-identifier policy documented and tested | Met | `docs/METHOD.md`, `test_studies.py`, `test_review.py` |
| Standalone validation scripts with instructions and limits | Met | `validation/` |
| Beginner intuition in lessons 6, 8, 12 | Met; not tried on a learner | lesson sources |
| Real browser zoom at 200 % | Met in Edge for all pages; not done in Firefox | `smoke.py::zoomed` |

## 4. Visual and accessibility

| Requirement | Status | Note |
|---|---|---|
| Every page at 390, 768, 1440 px, both themes | Met | 168 visits in Edge and 168 in Firefox |
| Mechanical accuracy of the animation | Met | pole angle true; position to scale; cart and rod sizes symbolic (stated) |
| Chart synchronisation | Met | one clock drives animation, cursors and the phase point |
| Keyboard and reduced motion | Met for the tested paths | |
| 200 % zoom | Met in Edge | the browser’s own zoom setting, all 28 pages |
| Screen reader, real phone, Safari | Not done | |
| README hero sharp and from the real site | Met | 2560 × 1720, `scripts/capture_hero.py` |

## 5. Reproducibility

| Requirement | Status | Note |
|---|---|---|
| Fresh clone install, tests, data rebuild with duration, environment, hashes | Met | `FINAL_RELEASE_CANDIDATE_REPORT.md` |
| Python 3.11 and Firefox | Met | local, Windows |
| CI workflow valid | Met locally (YAML parse, actionlint) | |
| Hosted CI, Linux | Met | all five jobs passed on commit `c0e5817` |
| Every JSON and CSV export | Met | stored files by `verify_data.py`; 88 browser downloads checked |

## 6–9. Positioning, privacy, benchmark, deliverables

| Requirement | Status | Note |
|---|---|---|
| Title, provenance, restrained voice, no hardware or novelty claim | Met | |
| Original study year verified, not invented | Met | files dated September 2025 |
| Privacy audit | Met | see the release report |
| Licences prepared as options | Met | `docs/licensing/PROPOSAL.md`, not in effect |
| External benchmark | Met, from page text only | references were not operated |
| Six documents | Met | `docs/review/` and `docs/PUBLICATION_CHECKLIST.md` |
| No publication, tag, Pages or profile change | Met | private repository; pushes approved by the author |
