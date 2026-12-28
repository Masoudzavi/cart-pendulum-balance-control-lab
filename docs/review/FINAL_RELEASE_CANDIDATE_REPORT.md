# Final release candidate report

**Cart–Pendulum Dynamics & Balance Control Lab**, version 1.0.0rc1. 28 December 2026.

Private and local: no remote, nothing pushed, published, tagged or enabled.

## Commit

Tested commit: `ec999184c709cf6c6d3b9ecbed594044e501175a`. The commit that adds this report changes only
documents under `docs/`.

## What is in it

A Python reference engine and a browser engine, stored studies, a static site with 14 lessons, 7
laboratories and 16 figures (28 pages), tests, a CI workflow and the review documents.

## Fresh-clone results

Environment: Windows 11 (build 26300), Node 26.15.0, Git 2.56.0, clone of the tested commit, new virtual
environments from `requirements.lock`.

| Check | Python 3.12.10 (NumPy 2.5.5, SciPy 1.18.1) | Python 3.11.18 (NumPy 2.4.6, SciPy 1.17.1) |
|---|---|---|
| Python tests | 225 passed, 1 skipped (380 s) | 225 passed, 1 skipped (531 s) |
| `verify_data.py` | data verified (400 s) | data verified (409 s) |
| Separate full data rebuild | 705 s; 19 of 19 files byte-identical | 427 s; 16 byte-identical, 3 differ in the last digit |

The three files that differ on 3.11 are `design.json`, `lab.json` (one value each, by 1e-9) and
`estimation.json` (251 values, at most 1e-6). Run identifiers and outcomes are identical. Times are wall
clock on a laptop with other work running and are not a benchmark.

| Other check (fresh clone) | Result |
|---|---|
| JavaScript tests | 39 passed, 0 failed, 0 skipped |
| Redrawing figures and rebuilding pages | no file changed |
| Browser, Edge (Chromium 159) | 28 pages, 168 visits, 80 downloaded files checked, 0 problems |
| Browser, Firefox 162 (Playwright build) | the same, 0 problems |
| CI workflow | YAML parses, `actionlint` reports nothing; **never run on GitHub** |

**The skipped test** is the identifier scan, which needs a private pattern. It was run separately in the
working copy with the pattern derived locally: 7 of 7 privacy tests passed.

The first 3.11 attempt did not run at all because of an error in the review script; it was rerun on the same
commit. An earlier full run found one test with too tight a tolerance, corrected before the tested commit.

## Corrections since Stage 2

Eighteen numbered defects, listed with cause, fix, evidence and test in `STAGE3_ENGINEERING_REVIEW.md`. The
most consequential: stored observer runs started from an unrecorded zero estimate; three statements on the
site were not supported; Python 3.11 could not build the pages; downloads did not record the plant; run
identifiers depended on the platform. No stored outcome, gain or metric was found to be wrong. One study run
was added (observer started at the true angle). Run identifiers changed because of the new hashing rule.

## Privacy

Every object in the history (614 at the time of the scan), file names, binaries, commit metadata and messages
were searched for the identifier, names taken from the report, private folder names and personal addresses.
No hit except a three-character folder abbreviation occurring by chance inside the compressed pixel data of
one PNG. No run of eight words is shared with the original report. One author and committer address: the
GitHub no-reply address. Original private files stay outside the repository.

## Downloads made for this review

At your request to test them: Python 3.11.18 and Playwright's Firefox, into a temporary folder, removed
afterwards. Test tools (`sympy`, `playwright`, `actionlint`, `pyyaml`, `uv`) went into a temporary
environment, also removed. The project's dependencies are unchanged.

## Limitations

- Simulation only. No hardware, measured data, MATLAB, actuator dynamics, dry friction or quantisation.
- Fixed controller gains; no MPC, integral action, swing-up or Kalman filter.
- Recovery is a finite-time test; sampled cases are not a region of attraction.
- Not tested: Linux, macOS, Safari, a real phone, touch input, a screen reader, hosted CI.
- No independent person has reviewed the science or worked through the lessons.
- Partly met design contracts: see `REQUIREMENTS_TRACEABILITY_MATRIX.md`, section 3.

## Publication blockers

1. Licence confirmation.
2. Right to publish a rebuild of the coursework study.
3. Private push and a green CI run.
4. Your final review.

## Stored data hashes (SHA-256)

| File | Bytes | SHA-256 |
|---|---:|---|
| `angle_only.csv` | 619 | `75ccfdc92acf91861b596d676bb8dfcf04b21429f4f7fa1fa6386e155b0ba672` |
| `angle_only.json` | 37931 | `84fcc8836e7c873f0862ad7c70053868b1ddd593bb84baca057aceca1416700a` |
| `benchmark.csv` | 2425 | `39b6bbf81cc59f1ad2be96d25032c58d02aa9cb31f5142035754528b9648bca6` |
| `benchmark.json` | 233818 | `106bef51b33363411de527010f962a5e1ac34f06c3fa324e153f687d97756fbc` |
| `benchmark_traces.csv` | 280618 | `80e7ff4e5372fab31214c9fa8e6515fb93a4ca367a2b382353d48029df1f67a7` |
| `design.json` | 1420 | `861dc337157bd3ba8cfb0c42781186a1e6d4cf9bed189181d27b7ea826457bbf` |
| `disturbance.csv` | 1785 | `df46112de403e5796a1048ee5ff51550be07fd506873d1e4122888937cf4bc8f` |
| `disturbance.json` | 166288 | `0405888e753d34e91e354328d159714f6c1aa0b42ffb676d83be42660114a4e5` |
| `estimation.csv` | 1216 | `5b55017cb3683c88b71c6710f66286b1053a40ad94c30fe0e35124369d5ea908` |
| `estimation.json` | 438629 | `56b6318f6fa1076f15d9c48ce3f21e681c23c5667f685414e1864bdc0e8140d6` |
| `lab.json` | 2790 | `bf8c847db6531251b51fedc3cdb2156c12a440ff9b6e707c17d956471ff9dded` |
| `mismatch.csv` | 566 | `37d0481afed0e16907f944a027b4f26e450a67dacd098e95d5e06c13968d9ee1` |
| `mismatch.json` | 1906 | `e536012942cbd810690450174653d362a8cea29c74818d660cd80ef6691c5be1` |
| `parity.json` | 74731 | `4d1eb0f7f643d5fa2e1d6cd2f0b625fb5ab2d7f7c755073d2725ad52ac0f7958` |
| `sampling.csv` | 2392 | `53a2183ba9003960d27355181f583ae0825a8072c3a9302563d5eb009c2fa3fb` |
| `sampling.json` | 428496 | `d19090d8517a247e63508e0d0071df3b792237bb610b9e0024df0c955d50dae7` |
| `stress.csv` | 4761 | `b46e7a972921e9a04b9139ed50952ab69c793657ac4be5b3210215b5e710c520` |
| `stress.json` | 416736 | `0b06040a268494583042f4fe76310efbfb99ff912402d3e42e71f1e2db353546` |
| `threshold_sweep.csv` | 16223 | `80f1c4da6f8a59836d661fd9032a618f7350891b833f52b43ccee34538f71734` |
| `threshold_sweep.json` | 43811 | `b5cad31dab755a2f0cbc18dbf5cf6d5f94a5a60d4aac6ff0d2206e9315b577f2` |
