# Repeatable scientific checks

These scripts re-derive the model and test the stored results **without importing the project**. They restate
the physical parameters and design targets and read only the files in `site/data` to compare with.

```
python -m venv .venv-validation
.venv-validation/Scripts/python -m pip install -r validation/requirements.txt    # Linux/macOS: bin/python
python validation/check_model.py
python validation/check_studies.py
python validation/check_studies.py --sweep
python validation/check_claims.py
```

Each prints one line per check and exits non-zero on any failure.

| Script | Checks | Tolerance |
|---|---|---|
| `check_model.py` | symbolic Euler–Lagrange derivation; A, B, poles; gains (two Riccati methods); transfer function and zero; ranks | 1e-6 relative for matrices, 1e-5 for gains against stored values |
| `check_studies.py` | 36 limit, 12 disturbance, 18 sampling and 3 angle-only runs; with `--sweep` the 300 sweep cases | same terminal event; stop time within 2e-3 (relative to at least 1 s); same recovery verdict |
| `check_claims.py` | doubling times, direction of first motion, force threshold, mass boundary | stated in each line |

## Limits of this evidence

- **This is not an independent peer review.** The scripts were written by the same development assistant that
  helped build the project, after it, and may share a misunderstanding. A third party can read and run them.
- They share SciPy, NumPy and the Riccati and placement routines with the project's reference engine. The
  symbolic derivation, event handling, discretisation loop and second Riccati route do not.
- The browser engine is not covered here; it is compared with the Python engine in `tests/js`.
- The noise study is not repeated sample for sample, because it depends on the project's generator.
- Simulation only: nothing is compared with a physical system.
