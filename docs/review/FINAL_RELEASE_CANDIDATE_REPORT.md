# Final corrective release candidate report

**Cart–Pendulum Dynamics & Balance Control Lab**, version 1.0.0rc2. 29 December 2026.

Pushed to a private GitHub repository with the author's approval. Nothing is published, tagged or enabled.

## Commit

Tested commit: `da206f7f0719e03779dd9439e371e7708c543168`. The commit that adds this report changes only
`docs/`, one line of the README's known limitations and the version number in `pyproject.toml`.
Baseline: release candidate 1, `910fec1`.

## What changed since release candidate 1

- Lesson 7: adjustable closed-loop poles with the gain computed in the browser (Ackermann).
- Lesson 12: labelled poles and zeros, frequency marks, and the limits of reading an unstable plant's response.
- Lesson 13: applied and commanded force shown separately, with the authority, cart motion and reason for stopping.
- A browser run that passed through the decoupling singularity and reported the wrong reason (D19).
- Stored traces now verified sample by sample against a full-rate recomputation.
- A documented and tested run-identifier policy. **All run identifiers changed.**
- Standalone checks in `validation/`, written by the same development assistant: not an independent peer review.
- Gentler openings to lessons 6, 8 and 12; a check at real 200 % browser zoom.

No MPC, swing-up, Kalman filtering, integral control or reinforcement learning was added.
Defects are described in `STAGE3_ENGINEERING_REVIEW.md`.

## Fresh-clone results

Environment: Windows 11 (build 26300), Node 26.15.0, Git 2.56.0, clone of the tested commit, new virtual
environments from the lock files.

| Check | Python 3.12.10 (canonical) | Python 3.11.18 (NumPy 2.4.6, SciPy 1.17.1) |
|---|---|---|
| Python tests | 237 passed, 1 skipped | 237 passed, 1 skipped |
| `verify_data.py` | data verified | data verified |
| Separate full data rebuild | 19 of 19 files byte-identical | 16 byte-identical; 3 differ in the last digit |

| Other check (fresh clone) | Result |
|---|---|
| JavaScript tests | 51 passed, 0 failed, 0 skipped |
| Redrawing figures and rebuilding pages | no file changed |
| Browser, Edge (Chromium 159) | 28 pages, 168 visits, 88 downloaded files checked, 0 problems |
| Real 200 % zoom, Edge | 28 pages, 0 problems |
| Browser, Firefox 162 (Playwright build) | 168 visits, 88 downloaded files checked, 0 problems |
| `validation/check_model.py` | 25 of 25 checks passed |
| `validation/check_studies.py --sweep` | all 69 stored runs and 300 of 300 sweep cases: same outcome and stop time |
| `validation/check_claims.py` | 9 of 9 checks passed |
| CI workflow | `actionlint` reports nothing; see “Hosted CI” |

On 3.11 the files that differ are `design.json` and `lab.json` (one value each, by 1e-9) and
`estimation.json` (251 values, at most 1e-6). Verification passes and the 3.12 files remain the stored ones.

**The skipped test** is the identifier scan, which needs a private pattern; it is run separately in the
working copy before the report commit.

**Two sessions.** In the first attempt, the Python 3.11 and validation environments could not be installed
because the network was unavailable. Only those parts were rerun, on the same commit; nothing they test had
changed. Wall-clock times are not quoted: the laptop slept and carried other work, so they mean nothing as a
benchmark. CI was linted in the working copy, not the clone.

## Hosted CI

First run, commit `8cf6dd6`: the four test jobs passed; the browser job reported 3 problems, two refused
connections to its local test server and one experiment that then did not load. The server's connection queue
was enlarged from 5 (commit `c0e5817`, a change to `tests/browser/smoke.py` only). Second run, `c0e5817`:
all five jobs passed.

| Job | Result |
|---|---|
| Ubuntu and Windows, Python 3.11 and 3.12 | 237 passed, 1 skipped; 51 JavaScript tests; data verified; three validation scripts |
| Windows, Edge (Chromium 159) | 28 pages, 168 visits, 88 downloaded files, 200 % zoom, 0 problems |

The identifier scan is skipped there: no secret is stored on GitHub. CI runs `check_studies.py` without
`--sweep` and does not run Firefox or compare rebuilt data byte for byte.

## Changed files

- `.github/workflows/ci.yml`
- `README.md`
- `content/pages/experiment-titles.json`
- `docs/DEVELOPMENT.md`
- `docs/METHOD.md`
- `scripts/build_site.py`
- `scripts/verify_data.py`
- `site/assets/js/charts.js`
- `site/assets/js/design.js` (new)
- `site/assets/js/engine/simulate.js`
- `site/assets/js/experiment.js`
- `site/assets/js/experiments.js`
- `src/cartpendulum/experiments.py`
- `src/cartpendulum/export.py`
- `src/cartpendulum/labdata.py`
- `src/cartpendulum/parity.py`
- `src/cartpendulum/simulation.py`
- `src/cartpendulum/verify.py` (new)
- `tests/browser/smoke.py`
- `tests/js/design.test.mjs` (new)
- `tests/js/experiments.test.mjs`
- `tests/js/gaps.test.mjs`
- `tests/python/test_review.py`
- `tests/python/test_studies.py`
- `validation/README.md` (new)
- `validation/check_claims.py` (new)
- `validation/check_model.py` (new)
- `validation/check_studies.py` (new)
- `validation/common.py` (new)
- `validation/requirements.txt` (new)

Plus 33 generated files (pages, stored data and figures).

## Privacy

All 746 objects in the history up to the tested commit, file names, binaries, commit metadata and messages were
searched for the identifier, names taken from the report, private folder names and personal addresses. The only
hit is a three-character folder abbreviation occurring by chance in the compressed pixel data of one PNG. No
run of eight words is shared with the original report. One author address: the GitHub no-reply address. The
privacy tests, with the identifier pattern derived locally, passed 7 of 7. Original private files stay outside
the repository.

## Downloads made for testing

Python 3.11.18, Playwright's Firefox, and test tools (`sympy`, `playwright`, `actionlint`, `pyyaml`, `uv`)
went into temporary folders, removed afterwards. The project's dependencies are unchanged.

## Limitations

- Simulation only. No hardware, measured data, MATLAB, actuator dynamics, dry friction or quantisation.
- Only closed-loop poles can be chosen; the plant and the LQR weights are fixed.
- Recovery is a finite-time test; sampled cases are not a region of attraction.
- The lessons have not been tried on a learner, and no independent person has reviewed the science.
- Accessibility: not tested with a screen reader or touch input; charts are SVG with text summaries and tables
  where provided; 200 % zoom was checked in Edge only.
- Not tested: macOS, Safari, a real phone. Linux was tested in CI only, without a browser.

## Unresolved publication blockers

1. Your confirmation of the licences (proposed: MIT for code, CC BY 4.0 for text and figures).
2. Your right to publish a rebuild of the 2025 coursework study.
3. Your final review.

## Stored data hashes (SHA-256)

| File | Bytes | SHA-256 |
|---|---:|---|
| `angle_only.csv` | 619 | `75ccfdc92acf91861b596d676bb8dfcf04b21429f4f7fa1fa6386e155b0ba672` |
| `angle_only.json` | 37931 | `84fcc8836e7c873f0862ad7c70053868b1ddd593bb84baca057aceca1416700a` |
| `benchmark.csv` | 2425 | `39b6bbf81cc59f1ad2be96d25032c58d02aa9cb31f5142035754528b9648bca6` |
| `benchmark.json` | 233818 | `106bef51b33363411de527010f962a5e1ac34f06c3fa324e153f687d97756fbc` |
| `benchmark_traces.csv` | 280618 | `80e7ff4e5372fab31214c9fa8e6515fb93a4ca367a2b382353d48029df1f67a7` |
| `design.json` | 1420 | `861dc337157bd3ba8cfb0c42781186a1e6d4cf9bed189181d27b7ea826457bbf` |
| `disturbance.csv` | 1785 | `e9cac76ff27f082f670e9b5c957614df47e2401547a059ab845c1d5527f3218e` |
| `disturbance.json` | 166288 | `e18cd8ad93e1048ace2a0755a5b257ba3b6f280daad0c07b0c430be09cc6f5d9` |
| `estimation.csv` | 1216 | `dbca57dc5763c01039a52f664c7e37c6a8d535c942f674fdd8694ce3a7a2967a` |
| `estimation.json` | 438629 | `78f4007e310410cff2dcd4bcf1939f469158c3301380c611158c2ecac5e0672a` |
| `lab.json` | 3843 | `ec1a11c3b9a3aef9969d4c7168985f004cd34609b97892d882ee1ff7014c7a44` |
| `mismatch.csv` | 566 | `37d0481afed0e16907f944a027b4f26e450a67dacd098e95d5e06c13968d9ee1` |
| `mismatch.json` | 1906 | `e536012942cbd810690450174653d362a8cea29c74818d660cd80ef6691c5be1` |
| `parity.json` | 80294 | `a1ba5bd0c2108e15333dc7c742ea00419030b5acf03da3bcc24ad17a8f2f5123` |
| `sampling.csv` | 2392 | `f9dee6dd8075a1e9c37a0dac71492580a1a994b38211daec4cd8a2a3fc48f2c2` |
| `sampling.json` | 428496 | `1d30a66df4e5c1fa79f1dbd0e975a68a92ebbcf32758570bf87f05d7f34e81ba` |
| `stress.csv` | 4761 | `030b29a74ecc8f7aebb780fb5f8f5d14cadc2df81d6d7e7a39ea3e62622f57cb` |
| `stress.json` | 416736 | `ce1b122a4d13b14ee9a13b90f27ad10a39309035ecfe9c7b463be1f626ead905` |
| `threshold_sweep.csv` | 16223 | `b04209dab6847a84bb1d51c2af44260a4bbb5fc8b0beb239da72d0b384c596c4` |
| `threshold_sweep.json` | 43811 | `c190a243021a96d949949be185f727bd08bf5df877916322fc48899ee85a9457` |
