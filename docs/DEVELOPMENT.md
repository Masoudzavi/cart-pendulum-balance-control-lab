# Development

## Set up

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock     # Linux/macOS: .venv/bin/python
```

## Check

```
python -m pytest -q
node --test tests/js/*.test.mjs
python scripts/verify_data.py
```

`verify_data.py` compares the committed files with their hashes and with a fresh rebuild. After a
change to a model, controller or scenario, run `python scripts/build_data.py` and commit the result.

The identifier scan in `tests/python/test_privacy.py` runs only when `STUDENT_ID_PATTERN` is set.
Otherwise it is reported as skipped, not passed.

## Rules

- Every result carries an evidence label (see `METHOD.md`).
- Numbers quoted in the documentation are tested against the datasets.
- A claim that something works has a test that can fail.
- Private course files, personal details and textbook pages stay out of the repository.

## Verification limits

The results are numerical simulations in Python and JavaScript. They have not been verified in
MATLAB or on hardware.

## AI assistance

An AI coding assistant was used to write code, tests and documentation under the author's
direction. The checks above are what the results rest on.
